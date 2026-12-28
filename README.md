# RAG Assistant

[![CI](https://github.com/nafee29/rag-assistant/actions/workflows/ci.yml/badge.svg)](https://github.com/nafee29/rag-assistant/actions/workflows/ci.yml)

A chatbot that answers questions about your PDFs and shows the exact passage behind every answer. It respects document permissions, keeps track of document versions, and says so when it cannot find an answer.

## Demo

![Asking questions about sample policies: cited answers, the source PDF with the passage highlighted, an answer from an older version, and two documents that disagree](docs/demo.gif)

## Features

- **Cited answers.** Each citation opens the PDF at the highlighted passage. Numbers that do not appear in the cited passages trigger a warning.
- **Hybrid search.** Vector search and BM25 keyword search, joined by rank fusion and ordered by a cross-encoder reranker.
- **Versions.** Everyday questions use the current version of a document. "What was the rule in 2024?" uses the one that applied then.
- **Contradictions.** When retrieved documents give different answers, the reply shows both with their sources.
- **Permissions.** Private, shared and demo documents, enforced in the search index and again in the database. Sharing with everyone needs an admin's approval.
- **PDF ingestion.** Layout-aware parsing with tables and OCR for scans, in a background queue that recovers from crashes.
- **Operations.** Fallback models, daily limits, a trace and cost for every answer, a usage page for admins, and daily backups.
- **Evaluation.** 115 test questions. Search quality and permission leaks are checked on every pull request.

## Architecture

```mermaid
flowchart LR
  subgraph Ingestion
    A[Validate] --> B[Parse and OCR<br>Docling] --> C[Chunk by heading] --> D[Embed<br>Gemini]
  end
  D --> P[(Postgres<br>text, versions, owners)]
  D --> Q[(Qdrant<br>vectors, BM25)]
  subgraph Question
    E[Rewrite follow-up] --> F[Hybrid search<br>with access filter] --> G[Load text,<br>check access again] --> R[Rerank] --> H[Generate<br>cited answer] --> I[Verify citations<br>and numbers]
  end
  Q --> F
  P --> G
```

| Part | Technology |
|---|---|
| Website | Next.js, React, Tailwind CSS, Better Auth |
| API and worker | Python, FastAPI, SQLAlchemy, Procrastinate |
| Data | PostgreSQL, Qdrant |
| Models | Gemini for answers and embeddings, Groq as an optional backup, `gte-reranker-modernbert-base` running locally |
| Delivery | Docker Compose, GitHub Actions |

Design decisions:

- **Access is checked twice.** Qdrant filters by owner, and Postgres checks again when it loads the text. A test removes the first check and confirms that nothing leaks.
- **The model has no tools.** Instructions hidden in a PDF have nothing to trigger, and citations to passages it was never given are removed.
- **Models are switched only before the first word**, so one answer never mixes two models. An answer that a model cuts off is written again from the start.
- **New versions go live only when complete.** Unchanged passages keep their embeddings.
- **No LangChain.** The pipeline is small enough to read. Start with [`pipeline.py`](backend/app/ingest/pipeline.py) and [`answer.py`](backend/app/answer.py).

## Results

Search, measured with 115 questions about 39 sample PDFs, including look-alike manuals that differ only in their numbers:

| Search | Recall@1 | Recall@5 | MRR | Leaked passages |
|---|---|---|---|---|
| Vector only | 0.89 | 0.98 | 0.94 | 0 |
| Vector + BM25 | 0.76 | 0.98 | 0.87 | 0 |
| Vector + BM25 + reranking | 0.90 | 0.99 | 0.95 | 0 |

BM25 finds exact codes that vector search misses, but it also promotes passages that only share common words, so it pays off together with the reranker.

Answers from the full search, on the same questions with `gemini-3.5-flash-lite`:

| | Correct |
|---|---|
| Questions the documents answer | 93 of 95 |
| Questions they do not answer, or that the person may not see | 20 of 20 |

An answer counts only if it contains the expected fact and cites the right document. Vector search alone also scored 93 of 95, just before the last prompt change, so on this set reranking improves the search order more than the answers.

The documents are fictional, and the reranker and prompt were tuned on the same questions, so small differences should not be over-read.

## Getting started

Requires [Docker](https://docs.docker.com/get-docker/) and a [Gemini API key](https://aistudio.google.com/apikey). The free tier is enough, but Google may use what you send on it to improve its products, so use only non-confidential documents.

```bash
cp .env.example .env            # fill in BETTER_AUTH_SECRET and GEMINI_API_KEY
docker compose up --build
```

Open http://localhost:3000. The first start downloads about 1 GB of models. Then load the sample documents for "Try the demo", and make yourself an admin after signing up:

```bash
docker compose exec api python -m app.seed_demo
docker compose exec api python -m app.make_admin you@example.com
```

[Running a public server, and backups](docs/operations.md) covers HTTPS, Google sign-in and restoring a backup.

## Roles

| | Demo visitor | Member | Admin |
|---|---|---|---|
| Ask about the sample documents | Yes | No | No |
| Upload and ask about their own PDFs | No | Yes | Yes |
| Ask about shared documents | No | Yes | Yes |
| Share a document with everyone | No | With approval | Yes |
| See usage and costs | No | No | Yes |
| Questions per day | 10 | 100 | 100 |

Admins can open a private document only while its owner is asking to share it.

## Development

```bash
docker compose up -d postgres qdrant

cd backend
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload    # API
uv run python -m app.worker             # worker, in a second terminal

cd frontend                             # in a third terminal
npm install
set -a; . ../.env; set +a
npm run dev
```

```bash
cd backend
uv run pytest                                      # needs Postgres and Qdrant
uv run python ../evals/run.py                      # search scores, no API key needed
uv run python ../evals/run.py --answers reranked   # also generates and scores answers
```

## Limitations

- Time expressions such as "in 2024" are recognized in English only.
- Contradictions are detected among the passages retrieved for a question, not across the whole library, and the model can miss one.
- Password accounts are meant for local use: addresses are not verified and there is no password reset. A public server uses Google sign-in instead, which has not been tested with real credentials yet.
