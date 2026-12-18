# Progress Tracker

## Current Phase

Complete. Waiting for the human to commit and push.

## Current Goal

None.

## Completed

- Backend: parsing, chunking, embeddings, pgvector and in-memory stores,
  LLM providers (Anthropic, OpenAI-compatible), prompt, ingest and answer
  flow, FastAPI routes with SSE. 72 pytest tests pass, plus 8 pgvector
  tests that pass with `TEST_DATABASE_URL` set (80 total).
- Evaluation: 5-file synthetic corpus, 20 question pairs, script. Results
  in the README (hit@1 85%, hit@3 100%, hit@5 100% at default chunking).
- Frontend: upload and file list, question box, streaming answer with
  citation marks, cited and not-cited source cards, Stop, theme toggle.
- Dockerfiles and Compose (pgvector/pgvector:pg17, api, nginx web). Stack
  tested: upload and ask through nginx. Without an API key the stream
  returns the "not set up" error, as designed.
- README.

### Click-through record (Chrome, Vite dev server, local Postgres)

The LLM was a local stub that speaks the OpenAI streaming format. It copies
the first sentence of passage 1. It is not a language model. A real
Anthropic key was not available, so the real provider was not exercised.

- Page load, no files → Ask disabled with the reason "Upload a document
  first."
- Upload 2 markdown, 1 PDF, 1 .docx → per-file results; .docx refused with
  a clear message; the other three listed with chunk counts.
- Question → source cards appear, text streams in, citation mark [1] and the
  cited card with file name and score. "Other retrieved passages" opens.
- Stop during streaming → shows "Stopped.", Ask button returns.
- Off-topic question → "I can't find this in the uploaded documents." and
  "Closest passages (not cited)" open, with PDF page numbers shown.
- Dark mode → checked by screenshot; light checked too.
- Narrow window (556 px) → one column, no overflow seen.
- API with no key (Compose) → sources, then the setup message in the
  `error` event.
- Not clicked: the Remove button, the "Show full passage" toggle, and the
  citation link scroll. Their behavior is covered by code review only.
  Keyboard-only use was reviewed in code (native controls, labels, visible
  focus ring), not by tabbing.

### Add Xiaomi MiMo provider

- `LLM_PROVIDER=mimo` uses the OpenAI-compatible class with the base URL
  `https://api.xiaomimimo.com/v1` and `max_completion_tokens`. 77 pytest
  tests pass (5 new, with a fake client). Not tested against the real MiMo
  API: no key.

## In Progress

- None.

## Next Up

- Optional: re-ranking, hybrid search, OCR, a larger and real eval corpus.

## Open Questions

- None.

## Architecture Decisions

- fastembed (ONNX) for local embeddings. It avoids the large PyTorch
  install that sentence-transformers needs, and needs no API key.
- Protocols for `Embedder`, `VectorStore`, `LLM`. Tests use fakes.
- The eval script measures retrieval only and checks the answer text is in
  the retrieved chunk, not only the file.
- Streaming through `fetch` and a stream reader, because `EventSource`
  supports only GET and `/api/ask` is POST.
- The LLM is built in the lifespan. A missing key does not stop the API.
  Upload and search still work, and ask returns a message that says what to
  set.
- Eval default store is in memory, so a run cannot touch the user's
  documents. `--pgvector` is opt-in with a scratch database.

## Session Notes

- Never commit or push. Write the message for the human.
- Suggested commit message: `feat: ask-my-docs RAG app with FastAPI, pgvector, SSE streaming, and eval script`
- MiMo model has no default. The MiMo docs show `mimo-v2.6-pro` but other
  sources show `mimo-v2.5-pro`, so the user sets `LLM_MODEL`.

## Redesign 2026-12-11

The frontend has a new look that follows sentry.io. See
`context/ui-context.md`. Type check, production build, and browser
interaction tests passed. Changes are not committed.
