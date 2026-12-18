"""HTTP routes. Dependencies come in through `create_app`, so tests can pass fakes."""

import json
import logging
from collections.abc import Iterator
from contextlib import asynccontextmanager
from pathlib import PurePath

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field

from app import rag
from app.config import ConfigError, Settings
from app.embeddings import Embedder, FastEmbedEmbedder
from app.llm import LLM, UnavailableLLM, build_llm
from app.parsing import UnsupportedFile
from app.store import PgVectorStore, VectorStore

log = logging.getLogger("askmydocs")


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    k: int | None = Field(default=None, ge=1, le=20)


def sse(event: str, data: dict) -> str:
    # json.dumps writes no raw newline, so one data line is always enough.
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


def create_app(
    settings: Settings | None = None,
    embedder: Embedder | None = None,
    store: VectorStore | None = None,
    llm: LLM | None = None,
) -> FastAPI:
    settings = settings or Settings.from_env()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # Anything not passed in is built here, so a plain import of this module stays fast.
        if app.state.embedder is None:
            app.state.embedder = FastEmbedEmbedder(settings.embedding_model)
        if app.state.store is None:
            app.state.store = PgVectorStore(settings.database_url, app.state.embedder.dim)
        if app.state.llm is None:
            try:
                app.state.llm = build_llm(settings)
            except ConfigError as e:
                log.warning("%s", e)
                app.state.llm = UnavailableLLM(str(e))
        yield

    app = FastAPI(title="Ask My Docs", lifespan=lifespan)
    app.state.embedder, app.state.store, app.state.llm = embedder, store, llm

    @app.get("/api/health")
    def health() -> dict:
        return {"status": "ok"}

    @app.get("/api/config")
    def config() -> dict:
        return {
            "embeddingModel": settings.embedding_model,
            "llmProvider": settings.llm_provider,
            "llmModel": settings.llm_model or ("claude-sonnet-5-5" if settings.llm_provider == "anthropic" else ""),
            "llmConfigured": not isinstance(app.state.llm, UnavailableLLM),
            "topK": settings.top_k,
            "maxUploadMb": settings.max_upload_mb,
        }

    @app.get("/api/documents")
    def list_documents() -> list[dict]:
        return [
            {"id": d.id, "filename": d.filename, "chunks": d.chunks, "createdAt": d.created_at.isoformat()}
            for d in app.state.store.list_documents()
        ]

    @app.post("/api/documents")
    def upload(files: list[UploadFile] = File(...)) -> dict:
        limit = settings.max_upload_mb * 1024 * 1024
        results = []
        for f in files:
            name = PurePath((f.filename or "").replace("\\", "/")).name  # a base name only
            if not name:
                results.append({"filename": "", "error": "The file has no name."})
                continue
            data = f.file.read(limit + 1)
            if len(data) > limit:
                results.append({"filename": name, "error": f"The file is larger than {settings.max_upload_mb} MB."})
                continue
            try:
                r = rag.ingest(
                    name, data, app.state.embedder, app.state.store, settings.chunk_size, settings.chunk_overlap
                )
            except UnsupportedFile as e:
                results.append({"filename": name, "error": str(e)})
                continue
            results.append({"filename": name, "chunks": r.chunks, "pages": r.pages})
        return {"results": results}

    @app.delete("/api/documents/{document_id}", status_code=204)
    def delete_document(document_id: int) -> Response:
        if not app.state.store.delete_document(document_id):
            raise HTTPException(404, "No such document.")
        return Response(status_code=204)

    @app.post("/api/ask")
    def ask(req: AskRequest) -> StreamingResponse:
        question = req.question.strip()
        if not question:
            raise HTTPException(422, "Enter a question.")

        def frames() -> Iterator[str]:
            try:
                for event, data in rag.answer_events(
                    question,
                    req.k or settings.top_k,
                    app.state.embedder,
                    app.state.store,
                    app.state.llm,
                ):
                    yield sse(event, data)
            except Exception:  # for example the database is down: retrieval ran before any frame went out
                log.exception("ask failed")
                yield sse("error", {"message": "The search failed. Check the API log."})

        return StreamingResponse(
            frames(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    return app

