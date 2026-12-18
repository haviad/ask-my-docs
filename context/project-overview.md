# Ask My Docs

## Overview

Ask My Docs answers questions from documents the user uploads. The
user uploads PDF or markdown files. The server splits each file into
overlapping chunks, makes a vector for each chunk, and stores the
chunks with their file name and page. The user asks a question. The
server finds the most similar chunks and asks an LLM to answer from
those chunks only. The answer streams to the browser over Server-Sent
Events (SSE). The page shows each answer next to the passages that it
cites. If the documents do not hold the answer, the app says so.

## Goals

1. Every answer shows the passages it comes from (file name and page).
2. The app refuses to answer from outside knowledge.
3. The embedding model and the LLM provider change through env vars,
   with no code change.
4. A script measures retrieval quality (hit rate) on 20 questions.

## Core User Flow

1. User uploads one or more PDF or markdown files.
2. The file list shows each file with its chunk count.
3. User types a question.
4. Source passages appear first. The answer then streams in.
5. Citation marks like [1] link to the passage cards.
6. If the answer is not in the documents, the app says so.

## Features

### Ingestion

- `POST /api/documents` accepts PDF and markdown files.
- Chunks overlap, so a fact on a chunk edge is not lost.
- Each chunk keeps file name and page (PDF) in its metadata.
- Uploading a file with the same name replaces the old copy.

### Question answering

- `POST /api/ask` retrieves the top-k chunks (cosine similarity).
- The prompt tells the LLM to use only those chunks and to cite them.
- The reply streams as SSE: `sources`, `token`, `done`, `error`.

### Configuration

- Embedding model: `EMBEDDING_MODEL`.
- LLM: `LLM_PROVIDER` (`anthropic`, `openai`, or `mimo`), `LLM_MODEL`, API keys,
  `OPENAI_BASE_URL` for any OpenAI-compatible server, `MIMO_API_KEY` and
  `MIMO_BASE_URL` for Xiaomi MiMo.

### Evaluation

- `eval/run_eval.py` runs 20 question and expected-source pairs and
  prints hit rate at k = 1, 3, 5 and mean reciprocal rank.

## Scope

### In Scope

- FastAPI backend, pgvector store, React + TypeScript frontend.
- pytest tests, Docker Compose, README with evaluation results.

### Out of Scope

- Login and per-user document sets.
- OCR for scanned PDFs.
- Re-ranking and hybrid search.
- Conversation memory. Each question is separate.

## Success Criteria

1. `pytest` passes.
2. `docker compose up` starts the database, API, and web page.
3. An uploaded document is searchable in under 10 seconds for a
   normal file.
4. A question outside the documents gets the "cannot find" reply.
5. The README lists measured evaluation results.
