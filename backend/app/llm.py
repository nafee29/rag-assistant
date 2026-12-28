"""Model calls: Gemini first, Groq as backup, with usage recorded for every call.

Plain HTTP rather than an SDK, because the behaviour that matters here (how long to wait
for the first word, and when to move to the next model) needs control over the connection.
"""

import json
import logging
import re
import time
from collections.abc import Iterator
from dataclasses import dataclass, field

import httpx

from app.config import get_settings

log = logging.getLogger(__name__)

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta"
GROQ_URL = "https://api.groq.com/openai/v1"

# USD per million tokens (input, output) at paid rates, checked 2026-12-27.
# Gemini Flash prices are those in force from 2027-01-01.
PRICES: dict[str, tuple[float, float]] = {
    "gemini/gemini-3.8-flash": (1.50, 7.50),
    "gemini/gemini-3.5-flash-lite": (0.30, 2.50),
    "gemini/gemini-3.1-flash-lite": (0.25, 1.50),
    "groq/openai/gpt-oss-120b": (0.33, 0.71),
    "gemini/gemini-embedding-2": (0.20, 0.0),
}


class ModelError(Exception):
    """This model could not answer. Another one might."""


class CutOff(ModelError):
    """The answer stopped before its end, which looks like a normal end unless it is checked."""


class AllModelsFailed(Exception):
    pass


@dataclass
class Usage:
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: int = 0

    @property
    def cost_usd(self) -> float | None:
        price = PRICES.get(self.model)
        if price is None:
            return None
        return (self.input_tokens * price[0] + self.output_tokens * price[1]) / 1_000_000


@dataclass
class Turn:
    role: str  # "user" or "assistant"
    content: str


@dataclass
class Reply:
    """A streamed answer. `usage` is complete once `chunks` is exhausted."""

    model: str
    chunks: Iterator[str]
    usage: Usage
    failed: list[str] = field(default_factory=list)  # Models that were tried first.


@dataclass
class _Cooldown:
    """Skips a model for a while after it fails, so users don't wait for it every time.

    The pause doubles with each failure in a row, because a used-up daily limit or a long
    outage would otherwise make someone wait every minute.
    """

    until: dict[str, float] = field(default_factory=dict)
    failures: dict[str, int] = field(default_factory=dict)

    def active(self, model: str) -> bool:
        return time.monotonic() < self.until.get(model, 0)

    def start(self, model: str) -> None:
        settings = get_settings()
        pause = settings.model_cooldown_s * 2 ** min(self.failures.get(model, 0), 10)
        self.failures[model] = self.failures.get(model, 0) + 1
        self.until[model] = time.monotonic() + min(pause, settings.model_cooldown_max_s)

    def clear(self, model: str) -> None:
        self.failures.pop(model, None)


_cooldown = _Cooldown()
_http = httpx.Client()


def _gemini_key() -> dict[str, str]:
    return {"x-goog-api-key": get_settings().gemini_api_key.get_secret_value()}


def _sse_json(response: httpx.Response) -> Iterator[dict]:
    for line in response.iter_lines():
        if line.startswith("data: ") and line != "data: [DONE]":
            yield json.loads(line[6:])


def _gemini_stream(
    name: str, system: str, turns: list[Turn], usage: Usage, thinking: str, patience: float
) -> Iterator[str]:
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [
            {"role": "model" if t.role == "assistant" else "user", "parts": [{"text": t.content}]}
            for t in turns
        ],
        "generationConfig": {"thinkingConfig": {"thinkingLevel": thinking}},
    }
    url = f"{GEMINI_URL}/models/{name}:streamGenerateContent?alt=sse"
    with _http.stream(
        "POST", url, json=body, headers=_gemini_key(), timeout=_timeout(patience)
    ) as r:
        _started(r)
        finish = None
        for event in _sse_json(r):
            meta = event.get("usageMetadata", {})
            usage.input_tokens = meta.get("promptTokenCount", usage.input_tokens)
            if "candidatesTokenCount" in meta:
                usage.output_tokens = meta["candidatesTokenCount"] + meta.get(
                    "thoughtsTokenCount", 0
                )
            for candidate in event.get("candidates", []):
                finish = candidate.get("finishReason", finish)
                for part in candidate.get("content", {}).get("parts", []):
                    if part.get("text") and not part.get("thought"):
                        yield part["text"]
        if finish != "STOP":
            raise CutOff(f"{name} ended with {finish}")


def _groq_stream(
    name: str, system: str, turns: list[Turn], usage: Usage, thinking: str, patience: float
) -> Iterator[str]:
    key = get_settings().groq_api_key.get_secret_value()
    body = {
        "model": name,
        "messages": [{"role": "system", "content": system}]
        + [{"role": t.role, "content": t.content} for t in turns],
        "stream": True,
        "stream_options": {"include_usage": True},
        "reasoning_effort": "low",  # Its lowest setting, whatever `thinking` says.
    }
    headers = {"Authorization": f"Bearer {key}"}
    url = f"{GROQ_URL}/chat/completions"
    with _http.stream("POST", url, json=body, headers=headers, timeout=_timeout(patience)) as r:
        _started(r)
        finish = None
        for event in _sse_json(r):
            if event.get("usage"):
                usage.input_tokens = event["usage"]["prompt_tokens"]
                usage.output_tokens = event["usage"]["completion_tokens"]
            for choice in event.get("choices", []):
                finish = choice.get("finish_reason") or finish
                if text := choice.get("delta", {}).get("content"):
                    yield text
        if finish != "stop":
            raise CutOff(f"{name} ended with {finish}")


_PROVIDERS = {"gemini": _gemini_stream, "groq": _groq_stream}


def _timeout(patience: float) -> httpx.Timeout:
    return httpx.Timeout(10, connect=5, read=patience)


def _started(response: httpx.Response) -> None:
    """Once a model responds, a pause must not cut its answer off: nobody can take over then."""
    _raise_for_status(response)
    response.request.extensions["timeout"]["read"] = get_settings().last_model_timeout_s


def _raise_for_status(response: httpx.Response) -> None:
    if response.is_error:
        response.read()
        raise ModelError(f"HTTP {response.status_code}: {response.text[:200]}")


def stream(models: list[str], system: str, turns: list[Turn], thinking: str = "low") -> Reply:
    """Start an answer with the first model that responds.

    Models are only switched before the first word, so one answer never mixes two models.
    """
    settings = get_settings()
    if not settings.groq_api_key.get_secret_value():
        models = [m for m in models if not m.startswith("groq/")]
    # If everything is cooling down, trying again beats refusing outright.
    candidates = [m for m in models if not _cooldown.active(m)] or models
    failed: list[str] = []
    for model in candidates:
        provider, name = model.split("/", 1)
        usage = Usage(model)
        started = time.monotonic()
        last = model == candidates[-1]
        patience = settings.last_model_timeout_s if last else settings.first_token_timeout_s
        words = _PROVIDERS[provider](name, system, turns, usage, thinking, patience)
        try:
            first = next(words)
        except (ModelError, httpx.HTTPError, StopIteration) as error:
            log.warning("%s failed, trying the next model: %r", model, error)
            _cooldown.start(model)
            failed.append(model)
            continue
        _cooldown.clear(model)
        return Reply(model, _rest(first, words, usage, started), usage, failed)
    raise AllModelsFailed("No model is available right now")


def _rest(first: str, words: Iterator[str], usage: Usage, started: float) -> Iterator[str]:
    yield first
    try:
        yield from words
    except httpx.HTTPError as error:
        raise CutOff(f"{usage.model} went silent: {error!r}") from error
    usage.latency_ms = int((time.monotonic() - started) * 1000)


def complete(
    models: list[str], system: str, prompt: str, thinking: str = "low"
) -> tuple[str, Usage]:
    reply = stream(models, system, [Turn("user", prompt)], thinking)
    return "".join(reply.chunks), reply.usage


def embed_documents(items: list[tuple[str, str]]) -> tuple[list[list[float]], Usage]:
    """Embed (title, text) pairs for storage."""
    return _embed([f"title: {title} | text: {text}" for title, text in items], patient=True)


def embed_query(question: str) -> tuple[list[float], Usage]:
    vectors, usage = _embed([f"task: search result | query: {question}"], patient=False)
    return vectors[0], usage


def _embed(texts: list[str], patient: bool) -> tuple[list[list[float]], Usage]:
    settings = get_settings()
    model = f"models/{settings.embedding_model}"
    usage = Usage(f"gemini/{settings.embedding_model}")
    started = time.monotonic()
    vectors: list[list[float]] = []
    for start in range(0, len(texts), settings.embedding_batch_size):
        body = {
            "requests": [
                {
                    "model": model,
                    "content": {"parts": [{"text": text}]},
                    "outputDimensionality": settings.embedding_dimensions,
                }
                for text in texts[start : start + settings.embedding_batch_size]
            ]
        }
        data = _post_with_retries(f"{GEMINI_URL}/{model}:batchEmbedContents", body, patient)
        vectors += [e["values"] for e in data["embeddings"]]
        usage.input_tokens += data.get("usageMetadata", {}).get("promptTokenCount", 0)
    if len(vectors) != len(texts):
        raise ModelError(f"Asked for {len(texts)} embeddings, got {len(vectors)}")
    usage.latency_ms = int((time.monotonic() - started) * 1000)
    return vectors, usage


def _post_with_retries(url: str, body: dict, patient: bool) -> dict:
    """Background work waits out the free tier's limit per minute. A person asking does not."""
    attempts, longest_wait = (6, 65.0) if patient else (2, 1.0)
    for attempt in range(attempts):
        last = attempt == attempts - 1
        wait = 2.0**attempt
        try:
            response = _http.post(url, json=body, headers=_gemini_key(), timeout=30)
        except httpx.TransportError as error:
            if last:
                raise ModelError(f"Embedding request failed: {error!r}") from error
        else:
            if response.is_success:
                return response.json()
            retryable = response.status_code == 429 or response.status_code >= 500
            if last or not retryable:
                _raise_for_status(response)
            wait = max(wait, _suggested_wait(response))
        time.sleep(min(wait, longest_wait))
    raise AssertionError("unreachable")


def _suggested_wait(response: httpx.Response) -> float:
    """Gemini says how long to wait inside the error, as in {"retryDelay": "34s"}."""
    match = re.search(r'"retryDelay":\s*"([\d.]+)s"', response.text)
    return float(match[1]) + 1 if match else 0.0
