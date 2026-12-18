# Code Standards

## General

- Keep each module small and single-purpose.
- Fix root causes. Do not add workarounds.
- Use the standard library first.

## Python

- Python 3.12 or newer. Type hints on all public functions.
- Use `dataclass` for plain data. Use `Protocol` for seams.
- Routes are plain `def`, so FastAPI runs them in a thread pool.
  Embedding and database calls block.
- No global state. Build dependencies in `create_app` or the lifespan.
- Name tests `test_<behavior>`. Use fake embedder, store, and LLM in
  tests. No network in the unit tests.

## TypeScript

- Strict mode is on.
- Do not use `any`. Use explicit interfaces.
- Check the shape of data from the network before use.

## Styling

- Use CSS custom properties from `ui-context.md`. No hex values in
  component rules.
- Plain CSS in `src/styles.css`.

## API

- Validate input with Pydantic models before any logic.
- Errors return `{"detail": "message"}` with a correct status code.
- Stream with `StreamingResponse` and `text/event-stream`.

## Data and Storage

- Plain SQL with psycopg. No ORM.
- Schema is created at startup with `IF NOT EXISTS`.

## File Organization

- `backend/app/` — application code.
- `backend/tests/` — pytest tests.
- `backend/eval/` — evaluation data and script.
- `frontend/src/` — React source. One component per file.
