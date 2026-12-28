import json

import httpx
import pytest
from pydantic import SecretStr

from app import llm

MODELS = ["gemini/main", "gemini/small", "groq/backup"]


def gemini_reply(*words: str, end: str | None = "STOP") -> httpx.Response:
    events = [
        {
            "candidates": [{"content": {"parts": [{"text": w}]}}],
            "usageMetadata": {"promptTokenCount": 10, "candidatesTokenCount": 5},
        }
        for w in words
    ]
    if end:
        events[-1]["candidates"][0]["finishReason"] = end
    return httpx.Response(200, text="".join(f"data: {json.dumps(e)}\n\n" for e in events))


@pytest.fixture
def serve(monkeypatch):
    """Replace the network with a function, and return the list of requested models."""
    monkeypatch.setattr(llm, "_cooldown", llm._Cooldown())

    def install(handler):
        asked = []

        def handle(request: httpx.Request) -> httpx.Response:
            path = request.url.path
            asked.append(
                "groq" if "groq" in request.url.host else path.split("/")[-1].split(":")[0]
            )
            return handler(asked[-1])

        monkeypatch.setattr(llm, "_http", httpx.Client(transport=httpx.MockTransport(handle)))
        return asked

    return install


def ask() -> tuple[str, str]:
    reply = llm.stream(MODELS, "system", [llm.Turn("user", "hi")])
    return "".join(reply.chunks), reply.model


def test_first_model_answers(serve):
    asked = serve(lambda model: gemini_reply("Hel", "lo"))
    assert ask() == ("Hello", "gemini/main")
    assert asked == ["main"]


def test_overloaded_model_is_replaced_then_skipped(serve):
    def handler(model):
        return httpx.Response(503) if model == "main" else gemini_reply("ok")

    asked = serve(handler)
    assert ask() == ("ok", "gemini/small")
    assert ask() == ("ok", "gemini/small")
    assert asked == ["main", "small", "small"]


def test_slow_model_is_replaced(serve):
    def handler(model):
        if model == "main":
            raise httpx.ReadTimeout("silence")
        return gemini_reply("ok")

    serve(handler)
    assert ask()[1] == "gemini/small"


def test_only_the_last_model_gets_a_long_wait(monkeypatch):
    settings = llm.get_settings()
    waits = []

    def handle(request: httpx.Request) -> httpx.Response:
        waits.append(request.extensions["timeout"]["read"])
        raise httpx.ReadTimeout("silence")

    monkeypatch.setattr(llm, "_http", httpx.Client(transport=httpx.MockTransport(handle)))
    short, long = settings.first_token_timeout_s, settings.last_model_timeout_s
    for key, expected in (("test", [short, short, long]), ("", [short, long])):
        monkeypatch.setattr(llm, "_cooldown", llm._Cooldown())
        monkeypatch.setattr(settings, "groq_api_key", SecretStr(key))
        waits.clear()
        with pytest.raises(llm.AllModelsFailed):
            ask()
        assert waits == expected


def test_a_pause_after_the_first_word_gets_a_long_wait(monkeypatch):
    seen = []

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return gemini_reply("Hel", "lo")

    monkeypatch.setattr(llm, "_cooldown", llm._Cooldown())
    monkeypatch.setattr(llm, "_http", httpx.Client(transport=httpx.MockTransport(handle)))
    assert ask()[0] == "Hello"
    assert seen[0].extensions["timeout"]["read"] == llm.get_settings().last_model_timeout_s


@pytest.mark.parametrize("end", [None, "MAX_TOKENS"])
def test_an_answer_that_stops_early_is_noticed(serve, end):
    serve(lambda model: gemini_reply("These documents", " disagree:", end=end))
    with pytest.raises(llm.CutOff):
        ask()


def test_pauses_grow_until_the_model_works_again(monkeypatch):
    now = [0.0]
    monkeypatch.setattr(llm.time, "monotonic", lambda: now[0])
    cooldown, pauses = llm._Cooldown(), []
    for _ in range(7):
        cooldown.start("main")
        pauses.append(cooldown.until["main"] - now[0])
    assert pauses == [60, 120, 240, 480, 960, 1800, 1800]
    cooldown.clear("main")
    cooldown.start("main")
    assert cooldown.until["main"] - now[0] == 60


def test_backup_provider_answers_and_reports_usage(serve):
    def handler(model):
        if model != "groq":
            return httpx.Response(503)
        events = [
            {"choices": [{"delta": {"content": "from backup"}}]},
            {"choices": [{"delta": {}, "finish_reason": "stop"}]},
            {"choices": [], "usage": {"prompt_tokens": 7, "completion_tokens": 3}},
        ]
        body = "".join(f"data: {json.dumps(e)}\n\n" for e in events) + "data: [DONE]\n\n"
        return httpx.Response(200, text=body)

    serve(handler)
    reply = llm.stream(MODELS, "system", [llm.Turn("user", "hi")])
    assert "".join(reply.chunks) == "from backup"
    assert (reply.usage.input_tokens, reply.usage.output_tokens) == (7, 3)


def test_all_models_down(serve):
    serve(lambda model: httpx.Response(500))
    with pytest.raises(llm.AllModelsFailed):
        ask()


def test_cost_uses_real_token_counts():
    usage = llm.Usage("gemini/gemini-3.5-flash-lite", input_tokens=1_000_000, output_tokens=100_000)
    assert usage.cost_usd == pytest.approx(0.55)
    assert llm.Usage("unknown/model", 1, 1).cost_usd is None


def test_background_embedding_waits_as_long_as_gemini_asks(serve, monkeypatch):
    waits = []
    monkeypatch.setattr(llm.time, "sleep", waits.append)
    replies = [
        httpx.Response(429, text='{"error": {"details": [{"retryDelay": "34s"}]}}'),
        httpx.Response(200, json={"embeddings": [{"values": [0.1]}]}),
    ]
    serve(lambda model: replies.pop(0))
    vectors, _ = llm.embed_documents([("Title", "text")])
    assert vectors == [[0.1]]
    assert waits == [35.0]
