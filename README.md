# Ask My Docs

Upload PDF or markdown files, then ask questions. The app answers from your
files only, shows the passages that it used, and says so when the answer is
not in the files.

The backend is FastAPI with Postgres and pgvector. The frontend is React and
TypeScript. The answer streams to the browser over Server-Sent Events (SSE).

## The problem

A language model that answers from memory can invent facts. For questions about
your own documents, the answer must come from those documents, and you must
be able to check it. This app retrieves the passages that match a question,
tells the model to answer from them only, and shows each answer next to its
numbered source passages (file name and page).

## Architecture

```text
Upload ─▶ parse (pypdf / markdown) ─▶ chunk (800 chars, 150 overlap)
       ─▶ embed (fastembed, local ONNX) ─▶ Postgres + pgvector
                                          (text, file name, page, vector)

Ask ─▶ embed question ─▶ top-k by cosine similarity
    ─▶ prompt: "use only these passages, cite them, else say you cannot find it"
    ─▶ LLM stream ─▶ SSE: sources, token, token, ..., done
```

| Module (`backend/app`) | Job                                                    |
| ---------------------- | ------------------------------------------------------ |
| `parsing.py`           | File bytes to pages. PDF keeps page numbers.           |
| `chunking.py`          | Overlapping chunks. Cuts at paragraph, sentence, space.|
| `embeddings.py`        | `Embedder` protocol. fastembed implementation.         |
| `store.py`             | `VectorStore` protocol. pgvector and in-memory.        |
| `llm.py`               | `LLM` protocol. Anthropic, OpenAI-compatible, MiMo.    |
| `prompt.py`            | The prompt and the "cannot find it" sentence.          |
| `rag.py`               | `ingest` and `answer_events` use cases.                |
| `main.py`              | Routes and SSE framing. Built by `create_app`.         |

Design rules:

- The model sees only the retrieved passages and the question. The system
  prompt tells it to cite passages as `[1]`, and to reply with one fixed
  sentence when the passages do not hold the answer.
- Passages are data. The prompt tells the model to ignore instructions inside
  them, and a passage cannot close its own tag.
- If nothing is retrieved, the model is not called.
- The `sources` event goes out before the first `token`, so the page shows the
  evidence first.
- The page splits sources into cited ones (the number appears in the answer)
  and "not cited" ones. It does not trust the model to be right about
  citations, it only shows what the model wrote.
- Local embeddings (fastembed, ONNX) need no API key and no PyTorch install.
  The model downloads on first start, about 130 MB.
- The embedding size is read from the model. If the database holds vectors of
  another size, the API stops at start with a message that says why.

## Run it

You need Docker with Compose, and an API key for the language model.

```bash
cp .env.example .env     # then set ANTHROPIC_API_KEY
docker compose up --build
```

Open <http://localhost:8080>. The first start takes a while because the API
downloads the embedding model. The `models` volume keeps it for later runs.

Without a key the page still works for upload and search. Questions get the
message "The language model is not set up", and the page shows a notice.

### Choose the model and provider

All through environment variables (in `.env` for Compose):

| Variable            | Default                  | Meaning                                       |
| ------------------- | ------------------------ | --------------------------------------------- |
| `LLM_PROVIDER`      | `anthropic`              | `anthropic`, `openai`, or `mimo`.             |
| `LLM_MODEL`         | `claude-sonnet-5-5`      | Model name. Required for `openai`, `mimo`.    |
| `ANTHROPIC_API_KEY` |                          | Key for the `anthropic` provider.             |
| `OPENAI_API_KEY`    |                          | Key for the `openai` provider.                |
| `OPENAI_BASE_URL`   |                          | OpenAI-compatible server (Ollama, vLLM).      |
| `MIMO_API_KEY`      |                          | Key for the `mimo` provider.                  |
| `MIMO_BASE_URL`     | MiMo public endpoint     | Set it only for a Token Plan key.             |
| `EMBEDDING_MODEL`   | `BAAI/bge-small-en-v1.5` | Any text model that fastembed supports.       |
| `TOP_K`             | `5`                      | Passages sent to the model.                   |
| `CHUNK_SIZE`        | `800`                    | Characters in a chunk.                        |
| `CHUNK_OVERLAP`     | `150`                    | Characters shared by neighbor chunks.         |
| `MAX_UPLOAD_MB`     | `20`                     | Largest file.                                 |
| `DATABASE_URL`      | local Postgres           | Set by Compose.                               |

The MiMo public endpoint is `https://api.xiaomimimo.com/v1`. MiMo speaks the
OpenAI chat format, so it uses the same class as `openai`. Set `LLM_MODEL` to a
model name from your MiMo console.

A new embedding model with another vector size needs a new database:
`docker compose down -v`. Changing chunk settings applies to files uploaded
after the change.

Run the pieces without Docker (Python 3.12 or newer, uv, Node 24, pnpm,
Postgres with pgvector):

```bash
cd backend && uv sync
DATABASE_URL=postgresql://user@localhost/askmydocs \
  uv run uvicorn app.main:create_app --factory --port 8000
# in another terminal
cd frontend && pnpm install && pnpm dev    # http://localhost:5173
```

### API

| Method and path             | Result                                                   |
| --------------------------- | -------------------------------------------------------- |
| `POST /api/documents`       | Multipart `files`. Returns a result for each file.       |
| `GET /api/documents`        | Files with chunk counts.                                 |
| `DELETE /api/documents/{id}`| Removes a file and its chunks.                           |
| `POST /api/ask`             | Body `{"question":"…","k":5}`. Streams SSE.              |
| `GET /api/config`           | Provider and model names. No secrets.                    |

SSE events from `/api/ask`: `sources` (the numbered passages with file name,
page, text, score), `token` (`{"text": "…"}`), then `done` or `error`.

## Tests

```bash
cd backend
uv run pytest                                  # 72 tests, 8 skipped
TEST_DATABASE_URL=postgresql://user@localhost/scratch uv run pytest   # all 80
```

The unit tests use a fake embedder (hashed words), a fake LLM, and an
in-memory store, so they need no network. The 8 skipped tests run the same
store behavior tests on real Postgres with pgvector. Use a scratch database:
those tests drop the `chunks` and `documents` tables.

They cover chunking, PDF and markdown parsing (the tests build small PDFs),
the prompt, config and provider errors, the ingest and answer flow, and the
HTTP API including the SSE frames.

## Evaluation

`backend/eval/run_eval.py` checks retrieval on 20 question and expected-source
pairs (`dataset.jsonl`) over 5 markdown files (`corpus/`). A question is a hit
when one of the top-k chunks comes from the expected file and contains the
text that answers the question. This is stricter than "right file". The
script needs no language model and no API key.

```bash
cd backend
uv run python -m eval.run_eval
uv run python -m eval.run_eval --chunk-size 300 --chunk-overlap 60
uv run python -m eval.run_eval --pgvector postgresql://user@localhost/scratch
```

Results with `BAAI/bge-small-en-v1.5` (Apple M3):

| Chunk size / overlap | Chunks | Hit rate @1 | @3   | @5   | MRR   | Right file @1 |
| -------------------- | -----: | ----------: | ---: | ---: | ----: | ------------: |
| 800 / 150 (default)  |     10 |         85% | 100% | 100% | 0.925 |           95% |
| 300 / 60             |     27 |         85% | 95%  | 100% | 0.912 |           95% |

The pgvector store gave the same numbers as the in-memory store for the
default settings. A query takes about 3 ms in memory and 8 ms on pgvector,
after the embedding model has loaded.

How to read this:

- The corpus is synthetic: five short documents about an invented lab. I
  wrote it so each answer has one clear source. It is a regression check for
  chunking, embedding, and storage. It is not a benchmark of real-world
  documents.
- The corpus is small (10 to 27 chunks), so hit@5 is easy. Compare hit@1 and
  MRR when you change a setting.
- The questions use different words from the documents, for example "holiday"
  for "annual leave", so word matching alone does not pass.
- This measures retrieval only. It does not measure whether the model writes a
  correct answer or cites correctly.

## Limits

- No login. Run it on a trusted network.
- No OCR. A scanned PDF with no text layer is refused.
- No re-ranking, hybrid search, or conversation memory. Each question stands
  alone.
- The LLM streaming code was tested against a local OpenAI-compatible stub
  server and in unit tests with a fake model. No real Anthropic or MiMo key
  was used. Try your own key to test a real provider.
