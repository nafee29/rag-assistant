"""What happened while answering one question: each step, how long it took and what it cost.

Kept with the question in Postgres. It holds no text from the question or the documents, so
admins can look for slow or failing answers without reading what people asked.
"""

import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field

from app.llm import Usage


@dataclass
class Trace:
    steps: list[dict] = field(default_factory=list)
    first_word_ms: int | None = None
    outcome: str = "stopped"  # Until the end is reached: "answered", "not_found" or "failed".
    warned: bool = False
    _started: float = field(default_factory=time.monotonic)

    @contextmanager
    def step(self, name: str) -> Iterator[dict]:
        """Time a step. The caller can add details to the dictionary it gets."""
        started = time.monotonic()
        step: dict = {"name": name}
        self.steps.append(step)
        try:
            yield step
        finally:
            step["ms"] = _ms_since(started)

    def first_word(self) -> None:
        if self.first_word_ms is None:
            self.first_word_ms = _ms_since(self._started)

    def as_dict(self) -> dict:
        costs = [s["cost_usd"] for s in self.steps if s.get("cost_usd") is not None]
        return {
            "outcome": self.outcome,
            "warned": self.warned,
            "first_word_ms": self.first_word_ms,
            "total_ms": _ms_since(self._started),
            "cost_usd": sum(costs),
            "steps": self.steps,
        }


def model_details(usage: Usage) -> dict:
    return {
        "model": usage.model,
        "input_tokens": usage.input_tokens,
        "output_tokens": usage.output_tokens,
        "cost_usd": usage.cost_usd,
    }


def _ms_since(started: float) -> int:
    return round((time.monotonic() - started) * 1000)
