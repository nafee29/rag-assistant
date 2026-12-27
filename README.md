# RAG Assistant

Upload PDFs, ask questions, and see exactly where each answer comes from. Selecting a citation opens the PDF with the passage highlighted.

It works with any PDF. The sample documents are policies from a fictional company, because policies have versions, tables, scans and restricted files to test against.

## Status

| Milestone | State |
|---|---|
| 1. Foundation | Done |
| 2. Basic RAG: upload, chunking, vector search, cited answers | Done |
| 3. Better search: BM25, rank fusion, reranking | Next |
| 4. Trustworthy answers: tuned refusals, more output checks | Partly done |
| 5. Login, roles and permissions | Planned |
| 6. Questions about past versions, contradiction detection | Planned |
| 7. Production finish: tracing, cost dashboard, backups | Planned |

**Do not put this online yet.** There is no login until milestone 5, so everyone who can open the app shares one account. The app refuses to start with `APP_ENV` set to anything but `development`.

## Run it

You need [Docker](https://docs.docker.com/get-docker/) and a [Gemini API key](https://aistudio.google.com/apikey).

```bash
cp .env.example .env   # then add your GEMINI_API_KEY
docker compose up --build
```

Open http://localhost:3000 and upload something from `sample_docs/`. The first PDF takes longer, because the PDF-reading models are downloaded once.

On Gemini's free tier, Google may use what you send to improve its products. Only use public or made-up documents with it.

## How it works

```mermaid
flowchart LR
  subgraph Upload, in the background
    A[Check file] --> B[Read PDF<br>Docling + OCR] --> C[Chunk by heading<br>up to 400 tokens] --> D[Embed<br>Gemini]
  end
  D --> P[(Postgres<br>text, versions, owners)]
  D --> Q[(Qdrant<br>vectors)]
  subgraph Question
    E[Make follow-ups<br>standalone] --> F[Search with<br>access filter] --> G[Load text,<br>check access again] --> H[Answer with<br>citations] --> I[Check<br>citations]
  end
  Q --> F
  P --> G
```

Choices worth knowing about:

- **Access is checked twice.** Qdrant filters by owner, then Postgres checks again when it loads the text. A test removes the first check and confirms that nothing leaks.
- **A new version goes live only when it is complete.** Until then, searches keep using the old one. Only chunks whose text or headings changed are embedded again.
- **Models have backups.** If a model is silent for 8 seconds, overloaded or out of quota, the next one answers. This happens only before the first word, so an answer never mixes two models.
- **The model has no powers.** It cannot call tools, so instructions hidden in a PDF have nothing to trigger. Citations to passages it was never given are removed.
- **No LangChain.** The pipeline is small enough to read: start with `backend/app/ingest/pipeline.py` and `backend/app/answer.py`.

## Scores

42 questions about 11 sample PDFs, asked as an employee outside HR. Answers came from `gemini-3.5-flash-lite` on the free tier.

| Stage | Recall@1 | Recall@5 | MRR | Correct answers | Correct refusals | Leaked passages | p95 time |
|---|---|---|---|---|---|---|---|
| Vector only | 0.96 | 1.00 | 0.99 | 97% | 100% | 0 | 2.8 s |

**These scores are high because the test is still easy.** With only 11 short documents, there is little to confuse the search, so better search methods could not show an improvement. Milestone 3 starts by adding many more similar documents.

- **Recall@k:** how often the right passage is among the first k results. Questions that need two separate passages cannot reach 1.0 at k = 1.
- **MRR:** how near the top the first right passage is; 1.0 means always first.
- **Correct answers:** the answer contains the expected facts and cites the right document.
- **Correct refusals:** the app says it could not find the answer when the documents do not contain it, or when the person may not see it.

## Develop

```bash
docker compose up -d postgres qdrant
cd backend
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload   # the API
uv run python -m app.worker            # in a second terminal: reads uploaded PDFs
cd ../frontend && npm install && npm run dev
```

```bash
cd backend
uv run pytest                                          # needs Postgres and Qdrant running
uv run python ../evals/run.py --name "My change"            # search scores, no API key needed
uv run python ../evals/run.py --name "My change" --answers  # also ask every question
uv run python ../sample_docs/build.py                  # rebuild the sample PDFs
```
