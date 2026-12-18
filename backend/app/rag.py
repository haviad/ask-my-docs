"""The two use cases: ingest a file, and answer a question."""

import logging
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

from app.chunking import chunk_text
from app.config import ConfigError
from app.embeddings import Embedder
from app.llm import LLM
from app.parsing import parse
from app.prompt import NOT_FOUND, SYSTEM, build_user_prompt
from app.store import Hit, NewChunk, VectorStore

log = logging.getLogger("askmydocs")

EMBED_BATCH = 64


@dataclass(frozen=True)
class IngestResult:
    filename: str
    chunks: int
    pages: int


def ingest(
    filename: str,
    data: bytes,
    embedder: Embedder,
    store: VectorStore,
    chunk_size: int,
    chunk_overlap: int,
) -> IngestResult:
    """Parse, chunk, embed, and store a file. Raises UnsupportedFile for a file that cannot be used."""
    pages = parse(filename, data)

    pieces: list[tuple[int | None, str]] = [
        (p.number, text) for p in pages for text in chunk_text(p.text, chunk_size, chunk_overlap)
    ]
    vectors: list[list[float]] = []
    for i in range(0, len(pieces), EMBED_BATCH):
        vectors += embedder.embed_documents([t for _, t in pieces[i : i + EMBED_BATCH]])

    chunks = [NewChunk(page, n, text, vec) for n, ((page, text), vec) in enumerate(zip(pieces, vectors, strict=True))]
    store.add_document(filename, chunks)
    return IngestResult(filename, len(chunks), len(pages))


def retrieve(question: str, embedder: Embedder, store: VectorStore, k: int) -> list[Hit]:
    return store.search(embedder.embed_query(question), k)


def source_json(n: int, h: Hit) -> dict[str, Any]:
    return {
        "n": n,
        "chunkId": h.chunk_id,
        "filename": h.filename,
        "page": h.page,
        "text": h.text,
        "score": round(h.score, 4),
    }


def answer_events(question: str, k: int, embedder: Embedder, store: VectorStore, llm: LLM) -> Iterator[tuple[str, dict]]:
    """Yield (event name, data) pairs: one `sources`, many `token`, then `done` or `error`."""
    hits = retrieve(question, embedder, store, k)
    yield "sources", {"sources": [source_json(n, h) for n, h in enumerate(hits, 1)]}

    if not hits:  # nothing to answer from, so the model is not asked
        yield "token", {"text": NOT_FOUND}
        yield "done", {}
        return

    try:
        for piece in llm.stream(SYSTEM, build_user_prompt(question, hits)):
            yield "token", {"text": piece}
    except ConfigError as e:
        yield "error", {"message": str(e)}
        return
    except Exception as e:  # provider errors vary a lot, and the stream is already open
        log.exception("LLM call failed")
        yield "error", {"message": f"The language model call failed ({type(e).__name__}). Check the API log."}
        return
    yield "done", {}
