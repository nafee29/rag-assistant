"""Score the app on evals/golden.json. Run from the backend folder:

    uv run python ../evals/run.py                    # score each kind of search
    uv run python ../evals/run.py --check            # and fail if one got worse
    uv run python ../evals/run.py --save             # and keep the scores
    uv run python ../evals/run.py --save --answers vector reranked  # also ask every question

It uses its own database and search collection, and rebuilds both every time. Embeddings are
kept in evals/embeddings.npz, so search scores need no API key unless text has changed.
"""

import argparse
import hashlib
import json
import os
import pickle
import re
import sys
import time
import uuid
from collections import defaultdict
from pathlib import Path

import numpy as np
import psycopg

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "backend"))

ADMIN_URL = os.environ.get("EVAL_ADMIN_URL", "postgresql://postgres:postgres@localhost:5432/")
os.environ["DATABASE_URL"] = (
    ADMIN_URL.replace("postgresql://", "postgresql+psycopg://") + "rag_eval"
)
os.environ["QDRANT_COLLECTION"] = "eval_chunks"
os.environ["STORAGE_DIR"] = str(ROOT / "storage" / "eval")

from alembic.config import Config  # noqa: E402

from alembic import command  # noqa: E402
from app import index, llm, storage  # noqa: E402
from app.answer import answer  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.db import new_session  # noqa: E402
from app.ingest import pipeline  # noqa: E402
from app.models import Conversation, Document, DocumentVersion, User  # noqa: E402
from app.search import search  # noqa: E402

DEPTH = 10
PER_MINUTE = 12
RERANKER = get_settings().reranker_model
# Each kind of search adds one thing to the one before it.
MODES = {
    "vector": {"keyword_search": False, "reranker_model": ""},
    "hybrid": {"keyword_search": True, "reranker_model": ""},
    "reranked": {"keyword_search": True, "reranker_model": RERANKER},
}


class EmbeddingCache:
    path = HERE / "embeddings.npz"

    def __init__(self) -> None:
        self.saved = dict(np.load(self.path)) if self.path.exists() else {}
        self.used: dict[str, np.ndarray] = {}
        self.fetch = llm._embed

    def __call__(self, texts: list[str], patient: bool):
        settings = llm.get_settings()
        prefix = f"{settings.embedding_model}:{settings.embedding_dimensions}:"
        keys = [hashlib.sha256((prefix + t).encode()).hexdigest()[:24] for t in texts]
        missing = {k: t for k, t in zip(keys, texts, strict=True) if k not in self.saved}
        usage = llm.Usage(f"gemini/{settings.embedding_model}")
        if missing:
            vectors, usage = self.fetch(list(missing.values()), patient=True)
            for key, vector in zip(missing, vectors, strict=True):
                self.saved[key] = np.array(vector, dtype=np.float16)
            np.savez_compressed(self.path, **self.saved)  # Survives a failed run.
        self.used.update({k: self.saved[k] for k in keys})
        return [self.saved[k].astype(float).tolist() for k in keys], usage

    def save(self) -> None:
        """Keep only what this run used, so the file does not grow forever."""
        if not self.path.exists() or self.used.keys() != set(np.load(self.path)):
            np.savez_compressed(self.path, **dict(sorted(self.used.items())))


def remember_parsing() -> None:
    """Reading 39 PDFs takes two minutes, so keep the result until a PDF or the reader changes."""
    folder = ROOT / "storage" / "eval-parsed"
    folder.mkdir(parents=True, exist_ok=True)
    settings = get_settings()
    readers = f"{settings.chunk_max_tokens} {settings.chunk_tokenizer}".encode()
    for name in ("parse.py", "chunk.py"):
        readers += (ROOT / "backend" / "app" / "ingest" / name).read_bytes()
    read = pipeline.parse, pipeline.chunk

    def cached(path: Path):
        saved = folder / hashlib.sha256(readers + path.read_bytes()).hexdigest()
        if not saved.exists():
            parse, chunk = read
            saved.write_bytes(pickle.dumps(chunk(parse(path))))
        return pickle.loads(saved.read_bytes())  # noqa: S301 - written by this script

    pipeline.parse, pipeline.chunk = cached, lambda chunks: chunks


def build_corpus() -> tuple[User, dict[uuid.UUID, str]]:
    """Load the sample PDFs. Returns the employee who asks, and each version's file name."""
    with psycopg.connect(ADMIN_URL + "postgres", autocommit=True) as admin:
        admin.execute("drop database if exists rag_eval with (force)")
        admin.execute("create database rag_eval")
    index.client().delete_collection("eval_chunks")
    index.ensure_collection()
    config = Config(ROOT / "backend" / "alembic.ini")
    config.set_main_option("script_location", str(ROOT / "backend" / "alembic"))
    command.upgrade(config, "head")

    names: dict[uuid.UUID, str] = {}
    with new_session() as db:
        employee = User(id=uuid.uuid4(), email="employee@example.com")
        hr = User(id=uuid.uuid4(), email="hr@example.com")
        db.add_all([employee, hr])
        db.commit()
        documents: dict[str, Document] = {}
        for path in sorted((ROOT / "sample_docs").glob("*.pdf")):
            source = (ROOT / "sample_docs" / "src" / f"{path.stem}.md").read_text()
            title = re.search(r"^title: (.*)$", source, re.M)[1]
            owner = hr if re.search(r"^restricted:", source, re.M) else employee
            if title not in documents:
                documents[title] = Document(id=uuid.uuid4(), owner_id=owner.id, title=title)
                db.add(documents[title])
            data = path.read_bytes()
            version = DocumentVersion(
                id=uuid.uuid4(),
                document_id=documents[title].id,
                number=int(re.search(r"^version: (\d+)$", source, re.M)[1]),
                filename=path.name,
                sha256=hashlib.sha256(data).hexdigest(),
                size_bytes=len(data),
            )
            db.add(version)
            db.commit()
            storage.save(version.id, data)
            pipeline.ingest(db, version.id)
            names[version.id] = path.stem
        return employee, names


def squash(text: str) -> str:
    """Compare words only: table borders and OCR spacing should not matter."""
    return re.sub(r"[^a-z0-9]", "", text.lower())


def score_search(golden: list[dict], user: User, names: dict[uuid.UUID, str]) -> dict:
    by_type = defaultdict(list)
    leaks, misses, reciprocal = 0, [], []
    recall: dict[int, list[float]] = {1: [], 5: []}
    seconds = []
    with new_session() as db:
        for item in golden:
            started = time.monotonic()
            found = search(db, user, item["question"], limit=DEPTH)
            seconds.append(time.monotonic() - started)
            wanted = [(e["doc"], squash(e["quote"])) for e in item["evidence"]]
            ranks = [
                next(
                    (
                        rank
                        for rank, p in enumerate(found, start=1)
                        if names[p.version_id] == doc and quote in squash(p.text)
                    ),
                    None,
                )
                for doc, quote in wanted
            ]
            if item["type"] == "restricted":
                leaks += sum(names[p.version_id] == wanted[0][0] for p in found)
            elif wanted:
                for depth, values in recall.items():
                    values.append(sum(r is not None and r <= depth for r in ranks) / len(ranks))
                hits = [r for r in ranks if r]
                reciprocal.append(1 / min(hits) if hits else 0.0)
                by_type[item["type"]].append(recall[1][-1])
                if recall[5][-1] < 1:
                    misses.append(f"{item['id']} {item['question']} (ranks {ranks})")
        db.commit()
    return {
        "recall_at_1": mean(recall[1]),
        "recall_at_5": mean(recall[5]),
        "mrr": mean(reciprocal),
        "leaked_passages": leaks,
        # Without the time to embed the question, which comes from the saved file.
        "median_seconds": round(float(np.median(seconds)), 2),
        "recall_at_1_by_type": {k: mean(v) for k, v in by_type.items()},
        "missed_at_5": misses,
    }


def score_answers(golden: list[dict], user: User, names: dict[uuid.UUID, str]) -> dict:
    def ask(item: dict) -> dict:
        with new_session() as db:
            conversation = Conversation(id=uuid.uuid4(), user_id=user.id, title="eval")
            db.add(conversation)
            db.commit()
            for attempt in range(4):
                started = time.monotonic()
                try:
                    *_, done = answer(db, user, conversation, item["question"])
                    break
                except llm.AllModelsFailed:
                    if attempt == 3:
                        raise
                    time.sleep(30)
            should_refuse = item["type"] in ("none", "restricted")
            cited = {names[p.version_id] for p in done.citations.values()}
            if should_refuse:
                ok = done.refused
            else:
                ok = (
                    not done.refused
                    and all(w.lower() in done.text.lower() for w in item["answer_contains"])
                    and all(e["doc"] in cited for e in item["evidence"])
                )
            return {
                "id": item["id"],
                "should_refuse": should_refuse,
                "ok": ok,
                "text": done.text,
                "warning": done.warning,
                "model": done.model,
                "cut_off": any(s.get("cut_off") for s in done.trace["steps"]),
                "seconds": time.monotonic() - started,
            }

    results = []
    for item in golden:
        started = time.monotonic()
        results.append(ask(item))
        # The free tier allows 15 answers a minute.
        time.sleep(max(0, 60 / PER_MINUTE - (time.monotonic() - started)))
    models = defaultdict(int)
    for r in results:
        models[r["model"]] += 1
    return {
        "correct_answers": mean([r["ok"] for r in results if not r["should_refuse"]]),
        "correct_refusals": mean([r["ok"] for r in results if r["should_refuse"]]),
        "p95_seconds": round(float(np.percentile([r["seconds"] for r in results], 95)), 1),
        "models": dict(models),
        "warnings": [f"{r['id']}: {r['warning']}" for r in results if r["warning"]],
        "cut_off": [r["id"] for r in results if r["cut_off"]],
        "wrong": [f"{r['id']}: {r['text'][:300]}" for r in results if not r["ok"]],
        "all": {r["id"]: r["text"] for r in results},
    }


def mean(values: list) -> float:
    return round(sum(values) / len(values), 3) if values else 0.0


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--answers", nargs="+", choices=MODES, default=[], help="also answer")
    parser.add_argument("--save", action="store_true", help="save the scores in evals/results")
    parser.add_argument("--check", action="store_true", help="fail if a saved score got worse")
    parser.add_argument("--only", help="ask only questions whose ID matches, such as none|fact-1")
    args = parser.parse_args()
    if args.only and (args.save or args.check):
        parser.error("--only scores part of the questions, so it cannot be saved or checked")

    golden = json.loads((HERE / "golden.json").read_text())
    if args.only:
        golden = [g for g in golden if re.search(args.only, g["id"])]
    cache = EmbeddingCache()
    llm._embed = cache
    remember_parsing()
    user, names = build_corpus()
    # All questions in one request, because the free tier limits requests per minute.
    cache([f"task: search result | query: {g['question']}" for g in golden], patient=True)
    problems = []
    for mode, settings in MODES.items():
        for key, value in settings.items():
            setattr(get_settings(), key, value)
        path = HERE / "results" / f"{mode}.json"
        saved = json.loads(path.read_text()) if path.exists() else {}
        scores = {"questions": len(golden), "search": score_search(golden, user, names)}
        if mode in args.answers:
            scores["answers"] = score_answers(golden, user, names)
        print(mode, json.dumps(scores, indent=2, ensure_ascii=False), flush=True)
        if scores["search"]["leaked_passages"]:
            problems.append(f"{mode}: restricted passages leaked")
        if args.check:
            # One question is worth about 0.01, so this allows two to change but not three.
            problems += [
                f"{mode}: {metric} fell to {scores['search'][metric]}"
                for metric in ("recall_at_1", "recall_at_5", "mrr")
                if scores["search"][metric] < saved["search"][metric] - 0.025
            ]
        if args.save:
            path.write_text(json.dumps(scores, indent=2, ensure_ascii=False) + "\n")
    if not args.only:
        cache.save()
    if problems:
        sys.exit("FAILED: " + "; ".join(problems))


if __name__ == "__main__":
    main()
