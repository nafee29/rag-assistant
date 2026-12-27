# RAG Assistant

Upload PDFs, ask questions, and see exactly where each answer comes from. Selecting a citation opens the PDF with the passage highlighted.

It works with any PDF. The sample documents are policies from a fictional company, because policies have versions, tables, scans and restricted files to test against.

![A question about 2024 answered from the old policy, and two documents that disagree](docs/versions-and-disagreement.png)

## Status

| Milestone | State |
|---|---|
| 1. Foundation | Done |
| 2. Basic RAG: upload, chunking, vector search, cited answers | Done |
| 3. Better search: BM25, rank fusion, reranking | Done |
| 4. Trustworthy answers: tuned refusals, checked numbers | Done, answers still to be scored again |
| 5. Login, roles, demo and daily limits | Done |
| 6. Questions about past versions, contradiction detection | Done |
| 7. Usage and cost page, approval before sharing, backups, crash recovery | Done |
| 8. Google sign-in, HTTPS, and a setup for a public server | Done, not online yet |

## Run it

You need [Docker](https://docs.docker.com/get-docker/) and a [Gemini API key](https://aistudio.google.com/apikey).

```bash
cp .env.example .env   # then fill in BETTER_AUTH_SECRET and GEMINI_API_KEY
docker compose up --build
```

Open http://localhost:3000, create an account, and upload something from `sample_docs/`. Two commands complete the setup:

```bash
docker compose exec api python -m app.seed_demo                    # documents for "Try the demo"
docker compose exec api python -m app.make_admin you@example.com   # make yourself an admin
```

The first start and the first PDF take longer, because the models that run on your computer (about 1 GB) are downloaded once. The API needs about 1.5 GB of memory.

On Gemini's free tier, Google may use what you send to improve its products. Only use public or made-up documents with it.

## Who can do what

| | Demo visitor | Member | Admin |
|---|---|---|---|
| Ask about the sample documents | Yes | No | No |
| Upload and ask about their own PDFs | No | Yes | Yes |
| Ask about documents shared with everyone | No | Yes | Yes |
| Share documents with everyone | No | After an admin agrees | Yes |
| Manage shared documents, see usage and costs | No | No | Yes |
| Read another person's private documents | No | No | Only if the owner asks to share them |
| Questions a day | 10, and 100 for all visitors together | 100 | 100 |

## How it works

```mermaid
flowchart LR
  subgraph Upload, in the background
    A[Check file] --> B[Read PDF<br>Docling + OCR] --> C[Chunk by heading<br>up to 400 tokens] --> D[Embed<br>Gemini]
  end
  D --> P[(Postgres<br>text, versions, owners)]
  D --> Q[(Qdrant<br>vectors, keywords)]
  subgraph Question
    E[Make follow-ups<br>standalone] --> F[Search by meaning<br>and by keyword,<br>with access filter] --> G[Load text,<br>check access again] --> R[Rerank] --> H[Answer with<br>citations] --> I[Check<br>citations]
  end
  Q --> F
  P --> G
```

Choices worth knowing about:

- **The website signs people in, and the API checks every request.** The website (Better Auth) keeps passwords and sessions. It gives the API a signed token that names the person and expires after 5 minutes. The API decides what each role may do.
- **Access is checked twice.** Qdrant filters by owner, then Postgres checks again when it loads the text. A test removes the first check and confirms that nothing leaks.
- **A new version goes live only when it is complete.** Until then, searches keep using the old one. Only chunks whose text or headings changed are embedded again.
- **Questions about the past use the version from that time.** The app reads the date a version applies from in the PDF, and the owner can correct it. "What was the rule in 2024?" then searches the version that applied in 2024. Plain code makes this choice, not a model, and it understands English wording only.
- **Disagreements are shown, not hidden.** If two current documents give different answers, the reply says so and cites both. This works on the passages found for a question. It does not scan the whole library for contradictions.
- **Models have backups.** If a model is silent for 8 seconds, overloaded or out of quota, the next one answers. This happens only before the first word, so an answer never mixes two models. A model that keeps failing is left alone for longer each time, up to 30 minutes.
- **The model has no powers.** It cannot call tools, so instructions hidden in a PDF have nothing to trigger. Citations to passages it was never given are removed.
- **Numbers are checked.** If an answer contains a number that is in neither the cited passages nor the question, or cites nothing, the app shows a warning below it. It cannot tell whether a number from the passage is used for the right thing.
- **Google sign-in replaces passwords on a public server.** Google has checked that the address is theirs, and there is no password to reset, so no email service is needed. On your own computer, password accounts work without any setup.
- **Every answer keeps a record of its steps.** "Answered in 3.1 s" under an answer opens the time each step took, which models did not respond, and the price. Admins see totals on `/admin`, without the text of anyone's question. This lives in Postgres instead of a separate tracing service, which would have needed several more servers.
- **What an admin approves cannot be swapped.** A new file cancels a waiting request, and a member must stop sharing a document before changing it.
- **Files survive a crash.** If the program that reads PDFs dies half-way, the file is picked up again within about 2 minutes. After 3 tries it is marked as failed, so one bad file cannot block the rest.
- **No LangChain.** The pipeline is small enough to read: start with `backend/app/ingest/pipeline.py` and `backend/app/answer.py`.

## Scores

115 questions about 39 sample PDFs, asked as an employee outside HR. Eight of the PDFs are robot manuals that differ only in their numbers, so finding a passage about the right topic is not enough.

| Search | Recall@1 | Recall@5 | MRR | Leaked passages | Search time |
|---|---|---|---|---|---|
| By meaning only | 0.89 | 0.98 | 0.94 | 0 | 0.01 s |
| + BM25 keywords, joined by rank | 0.76 | 0.98 | 0.87 | 0 | 0.01 s |
| + reranking | 0.90 | 0.99 | 0.95 | 0 | 0.6 s |

Search time is the median on 4 CPU cores, without the call that embeds the question. Smaller machines are several times slower.

Answers were last scored on an earlier set of 91 questions, with `gemini-3.5-flash-lite`. They have not been scored since the 24 newest questions and the current answer rules were added:

| Search | Correct answers | Correct refusals |
|---|---|---|
| By meaning only | 77 of 81 | 10 of 10 |
| + BM25 keywords and reranking | 78 of 81 | 10 of 10 |

- **Keywords alone made the order worse.** They find exact codes that search by meaning misses, such as `SB-2024-04`, but they also reward passages that merely share common words. They pay off together with a reranker, which only needs the right passage to be somewhere in its 12 candidates.
- **The reranker matters more than having one.** On the first 91 questions, the popular `ms-marco-MiniLM-L-6-v2` lowered recall@1 to 0.77 and `mxbai-rerank-xsmall-v1` reached 0.83. `gte-reranker-modernbert-base` reached 0.93.
- **The answers improved only slightly.** One more correct answer could be chance. The kind of mistake matters more: search by meaning alone once read an error code from the wrong robot's manual and stated it as fact. With reranking, all 3 misses were "I couldn't find that", although the right passage was among the first 5. Milestone 4 changed the answer rules to reduce those.
- **Read these numbers with care.** The documents are made up, and I chose the reranker on the same questions that score it. One question is worth about 0.01, so small differences mean little.

What the columns mean:

- **Recall@k:** how often the right passage is among the first k results.
- **MRR:** how near the top the first right passage is; 1.0 means always first.
- **Correct answers:** the answer contains the expected facts and cites the right document.
- **Correct refusals:** the app says it could not find the answer when the documents do not contain it, or when the person may not see it.

## What it looks like

Each answer can show how it was made:

![The steps behind an answer, with the time and model of each](docs/how-an-answer-was-made.png)

The admin page shows usage, waiting times and costs:

![Questions, waiting times and costs over 7 days](docs/admin.png)

## Put it online

You need a Linux server with 8 GB of memory (Intel, AMD or ARM), [Docker](https://docs.docker.com/engine/install/), and a name that points to the server's address. [DuckDNS](https://www.duckdns.org) gives names away for free.

1. Let ports 80 and 443 through the server's firewall. Some providers have a second firewall on their website.
2. In the [Google Cloud console](https://console.cloud.google.com/auth), create an OAuth client of the type "Web application". Add `https://YOUR-NAME/api/auth/callback/google` as a redirect address, and publish the app so that everyone can sign in.
3. Copy `.env.example` to `.env` and fill in everything, including the lines for a public server at the end.
4. Start it. The first start takes several minutes.

```bash
docker compose up --build --detach --wait
docker compose exec api python -m app.seed_demo
docker compose exec api python -m app.make_admin you@gmail.com   # after you signed in once
```

The HTTPS certificate is fetched and renewed by itself. To update later, run `git pull` and the first command again. Everything comes back after the server restarts.

All uploads together can take up to 5 GB. `MAX_TOTAL_UPLOAD_MB` in `.env` changes that, and every other limit in `backend/app/config.py` can be changed the same way.

## Backups

`docker compose up` also starts a small service that saves the database and all PDFs to `backups/` every day and keeps the last 7. GitHub's checks delete all documents and restore them this way for every change.

- **Copy the folder somewhere else too.** It is on the same disk as the originals.
- **Keep it private.** It holds everyone's documents.
- **Keep `BETTER_AUTH_SECRET` from `.env` as well.** It is not in the backup, and without it nobody can sign in after a restore on a new computer.

```bash
docker compose run --rm --no-deps backup once                 # back up now
docker compose stop web api worker                            # to restore, first stop the app
docker compose run --rm --no-deps backup restore 2026-12-27T100807Z   # a folder in backups/
docker compose up --detach --wait
docker compose exec api python -m app.reindex                 # rebuild the search index, no AI calls
```

The database from before the restore is kept under another name, so a wrong restore can be undone.

## Develop

```bash
docker compose up -d postgres qdrant
cd backend
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload   # the API
uv run python -m app.worker            # in a second terminal: reads uploaded PDFs
cd ../frontend && npm install
set -a; . ../.env; set +a              # the website reads its settings from here
npm run dev
```

```bash
cd backend
uv run pytest                                          # needs Postgres and Qdrant running
uv run python ../evals/run.py                          # search scores, no API key needed
uv run python ../evals/run.py --answers reranked       # also ask every question
uv run python ../sample_docs/generate.py               # rewrite the look-alike documents
uv run python ../sample_docs/build.py                  # rebuild the sample PDFs
```
