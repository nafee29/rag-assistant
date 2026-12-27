"""Read the question and each passage together, and score how well they fit.

The search index compares summaries (vectors) made in advance. A cross-encoder reads both texts
at once, which is slower but sharper, so it only sees the best candidates.
"""

from functools import lru_cache

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from app.config import get_settings


@lru_cache
def load():
    name = get_settings().reranker_model
    model = AutoModelForSequenceClassification.from_pretrained(name)
    return AutoTokenizer.from_pretrained(name), model.eval()


@torch.inference_mode()
def score(question: str, passages: list[str]) -> list[float]:
    """Higher is better. Scores are comparable only within one question."""
    if not passages:
        return []
    tokenizer, model = load()
    # Similar lengths go together, so short passages are not padded to the longest one.
    order = sorted(range(len(passages)), key=lambda i: len(passages[i]))
    scores = [0.0] * len(passages)
    for start in range(0, len(order), 8):
        batch = order[start : start + 8]
        inputs = tokenizer(
            [question] * len(batch),
            [passages[i] for i in batch],
            padding=True,
            truncation="longest_first",
            max_length=512,
            return_tensors="pt",
        )
        for i, value in zip(batch, model(**inputs).logits[:, 0].tolist(), strict=True):
            scores[i] = value
    return scores
