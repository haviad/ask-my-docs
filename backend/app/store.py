"""Vector stores: Postgres with pgvector, and an in-memory one for tests and the eval script."""

import itertools
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol

import numpy as np


@dataclass(frozen=True)
class Document:
    id: int
    filename: str
    chunks: int
    created_at: datetime


@dataclass(frozen=True)
class NewChunk:
    page: int | None
    ordinal: int
    text: str
    embedding: list[float]


@dataclass(frozen=True)
class Hit:
    chunk_id: int
    document_id: int
    filename: str
    page: int | None
    text: str
    score: float  # cosine similarity, 1 is identical


class VectorStore(Protocol):
    def add_document(self, filename: str, chunks: list[NewChunk]) -> Document:
        """Store a document. A document with the same file name is replaced."""
        ...

    def list_documents(self) -> list[Document]: ...

    def delete_document(self, document_id: int) -> bool: ...

    def search(self, embedding: list[float], k: int) -> list[Hit]: ...


class MemoryStore:
    def __init__(self) -> None:
        self._doc_ids = itertools.count(1)
        self._chunk_ids = itertools.count(1)
        self._docs: dict[int, Document] = {}
        self._chunks: list[tuple[int, int, NewChunk, np.ndarray]] = []  # chunk id, doc id, chunk, unit vector

    def add_document(self, filename: str, chunks: list[NewChunk]) -> Document:
        for d in [d for d in self._docs.values() if d.filename == filename]:
            self.delete_document(d.id)
        doc = Document(next(self._doc_ids), filename, len(chunks), datetime.now(UTC))
        self._docs[doc.id] = doc
        for c in chunks:
            v = np.asarray(c.embedding, dtype=np.float32)
            norm = np.linalg.norm(v)
            self._chunks.append((next(self._chunk_ids), doc.id, c, v / norm if norm else v))
        return doc

    def list_documents(self) -> list[Document]:
        return sorted(self._docs.values(), key=lambda d: d.created_at, reverse=True)

    def delete_document(self, document_id: int) -> bool:
        if self._docs.pop(document_id, None) is None:
            return False
        self._chunks = [c for c in self._chunks if c[1] != document_id]
        return True

    def search(self, embedding: list[float], k: int) -> list[Hit]:
        if not self._chunks:
            return []
        q = np.asarray(embedding, dtype=np.float32)
        norm = np.linalg.norm(q)
        q = q / norm if norm else q
        scores = np.array([float(v @ q) for _, _, _, v in self._chunks])
        top = np.argsort(-scores)[:k]
        hits = []
        for i in top:
            chunk_id, doc_id, c, _ = self._chunks[i]
            hits.append(Hit(chunk_id, doc_id, self._docs[doc_id].filename, c.page, c.text, float(scores[i])))
        return hits


class PgVectorStore:
    """Plain SQL with psycopg. One connection per call, so it is safe to share across threads."""

    def __init__(self, url: str, dim: int) -> None:
        self._url = url
        self._dim = dim
        self._init_schema()

    def _connect(self):
        import psycopg
        from pgvector.psycopg import register_vector

        conn = psycopg.connect(self._url)
        register_vector(conn)
        return conn

    def _init_schema(self) -> None:
        import psycopg

        with psycopg.connect(self._url) as conn:
            conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
            row = conn.execute(
                "SELECT atttypmod FROM pg_attribute WHERE attrelid = to_regclass('chunks') AND attname = 'embedding'"
            ).fetchone()
            if row is not None and row[0] != self._dim:
                raise RuntimeError(
                    f"The chunks table holds {row[0]}-dimension vectors, but the embedding model makes "
                    f"{self._dim}-dimension vectors. Use the old model again, or drop the tables and upload your files again."
                )
            conn.execute(
                "CREATE TABLE IF NOT EXISTS documents ("
                " id serial PRIMARY KEY,"
                " filename text NOT NULL UNIQUE,"
                " created_at timestamptz NOT NULL DEFAULT now())"
            )
            conn.execute(
                "CREATE TABLE IF NOT EXISTS chunks ("
                " id bigserial PRIMARY KEY,"
                " document_id integer NOT NULL REFERENCES documents(id) ON DELETE CASCADE,"
                " page integer,"
                " ordinal integer NOT NULL,"
                " text text NOT NULL,"
                f" embedding vector({self._dim}) NOT NULL)"
            )
            conn.execute("CREATE INDEX IF NOT EXISTS chunks_embedding_idx ON chunks USING hnsw (embedding vector_cosine_ops)")
            conn.execute("CREATE INDEX IF NOT EXISTS chunks_document_idx ON chunks (document_id)")

    def add_document(self, filename: str, chunks: list[NewChunk]) -> Document:
        with self._connect() as conn:
            conn.execute("DELETE FROM documents WHERE filename = %s", (filename,))
            doc_id, created_at = conn.execute(
                "INSERT INTO documents (filename) VALUES (%s) RETURNING id, created_at", (filename,)
            ).fetchone()
            with conn.cursor() as cur:
                cur.executemany(
                    "INSERT INTO chunks (document_id, page, ordinal, text, embedding) VALUES (%s, %s, %s, %s, %s)",
                    [(doc_id, c.page, c.ordinal, c.text, np.asarray(c.embedding, dtype=np.float32)) for c in chunks],
                )
        return Document(doc_id, filename, len(chunks), created_at)

    def list_documents(self) -> list[Document]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT d.id, d.filename, count(c.id), d.created_at FROM documents d"
                " LEFT JOIN chunks c ON c.document_id = d.id GROUP BY d.id ORDER BY d.created_at DESC, d.id DESC"
            ).fetchall()
        return [Document(r[0], r[1], r[2], r[3]) for r in rows]

    def delete_document(self, document_id: int) -> bool:
        with self._connect() as conn:
            return conn.execute("DELETE FROM documents WHERE id = %s", (document_id,)).rowcount > 0

    def search(self, embedding: list[float], k: int) -> list[Hit]:
        q = np.asarray(embedding, dtype=np.float32)
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT c.id, c.document_id, d.filename, c.page, c.text, 1 - (c.embedding <=> %s) AS score"
                " FROM chunks c JOIN documents d ON d.id = c.document_id"
                " ORDER BY c.embedding <=> %s LIMIT %s",
                (q, q, k),
            ).fetchall()
        return [Hit(r[0], r[1], r[2], r[3], r[4], float(r[5])) for r in rows]
