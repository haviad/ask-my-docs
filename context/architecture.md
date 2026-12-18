# Architecture Context

## Stack

| Layer      | Technology                       | Role                              |
| ---------- | -------------------------------- | --------------------------------- |
| API        | FastAPI, Uvicorn                 | Upload, ask, list, delete         |
| Embeddings | fastembed (ONNX, local)          | Text to vectors, no API key       |
| Vector DB  | Postgres 17 + pgvector           | Chunks, metadata, HNSW index      |
| LLM        | Anthropic SDK, OpenAI SDK        | Answer from context, streaming    |
| PDF        | pypdf                            | Text for each page                |
| Frontend   | React 19 + TypeScript + Vite     | Upload, ask, show citations       |
| Delivery   | Docker Compose, nginx            | db, api, web                      |

## System Boundaries

- `backend/app/config.py` — settings from env.
- `backend/app/parsing.py` — file bytes to pages of text.
- `backend/app/chunking.py` — pages to overlapping chunks.
- `backend/app/embeddings.py` — `Embedder` protocol and fastembed class.
- `backend/app/store.py` — `VectorStore` protocol, pgvector and
  in-memory classes.
- `backend/app/llm.py` — `LLM` protocol, Anthropic and OpenAI-compatible
  classes. MiMo uses the OpenAI-compatible class.
- `backend/app/prompt.py` — builds the prompt from chunks.
- `backend/app/rag.py` — `ingest` and `answer` use cases.
- `backend/app/main.py` — HTTP routes and SSE framing.
- `backend/eval/` — dataset, corpus, eval script.
- `frontend/` — React app.

## Data Flow

Ingest: upload → parse → chunk → embed (batch) → store with metadata.

Ask: question → embed (query) → top-k search → build prompt → LLM
stream → SSE events. The `sources` event goes out before the first
token.

## Storage Model

- **Postgres**: `documents` (id, filename unique) and `chunks`
  (document_id, page, ordinal, text, embedding `vector(N)`).
  N comes from the embedding model at startup. A mismatch with an
  existing table stops the app with a clear message.

## Auth and Access Model

- No auth. One trusted operator.
- API keys live in env vars only. They never go to the browser.

## Invariants

1. The LLM sees only the retrieved chunks and the question.
2. Retrieved text is data. The prompt tells the LLM to ignore any
   instruction inside it.
3. If no chunk is retrieved, the LLM is not called.
4. `sources` is sent before any `token`.
5. Routes depend on the `Embedder`, `VectorStore`, and `LLM`
   protocols, not on a provider class.
6. Upload size is capped. File names are reduced to a base name.
