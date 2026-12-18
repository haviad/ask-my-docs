"""The same behavior tests run on the in-memory store and, when TEST_DATABASE_URL is set, on Postgres."""

import os

import pytest

from app.store import MemoryStore, NewChunk, PgVectorStore
from tests.conftest import HashEmbedder

DB_URL = os.environ.get("TEST_DATABASE_URL")


@pytest.fixture(params=["memory", pytest.param("pgvector", marks=pytest.mark.skipif(not DB_URL, reason="TEST_DATABASE_URL not set"))])
def any_store(request):
    if request.param == "memory":
        return MemoryStore()
    import psycopg

    with psycopg.connect(DB_URL) as conn:
        conn.execute("DROP TABLE IF EXISTS chunks, documents CASCADE")
    return PgVectorStore(DB_URL, HashEmbedder.dim)


def chunks(emb: HashEmbedder, *texts: str, page: int | None = None) -> list[NewChunk]:
    vecs = emb.embed_documents(list(texts))
    return [NewChunk(page, i, t, v) for i, (t, v) in enumerate(zip(texts, vecs))]


def test_search_ranks_the_closest_chunk_first(any_store, embedder):
    any_store.add_document("a.md", chunks(embedder, "the plate reader needs calibration every month", "lunch is served at noon"))
    any_store.add_document("b.md", chunks(embedder, "badge access is given on day one"))

    hits = any_store.search(embedder.embed_query("how often is calibration of the plate reader needed"), 3)

    assert hits[0].filename == "a.md"
    assert "calibration" in hits[0].text
    assert hits[0].score > hits[1].score
    assert len(hits) == 3


def test_search_keeps_page_and_filename(any_store, embedder):
    any_store.add_document("manual.pdf", chunks(embedder, "error code 42 means the lid is open", page=7))

    hit = any_store.search(embedder.embed_query("error code 42"), 1)[0]

    assert (hit.filename, hit.page) == ("manual.pdf", 7)


def test_search_on_an_empty_store_returns_nothing(any_store, embedder):
    assert any_store.search(embedder.embed_query("anything"), 5) == []


def test_k_limits_the_hits(any_store, embedder):
    any_store.add_document("a.md", chunks(embedder, "one", "two", "three", "four"))
    assert len(any_store.search(embedder.embed_query("one"), 2)) == 2


def test_same_file_name_replaces_the_old_document(any_store, embedder):
    any_store.add_document("a.md", chunks(embedder, "old text about apples"))
    any_store.add_document("a.md", chunks(embedder, "new text about pears", "more new text"))

    docs = any_store.list_documents()
    assert [(d.filename, d.chunks) for d in docs] == [("a.md", 2)]
    assert all("apples" not in h.text for h in any_store.search(embedder.embed_query("apples"), 5))


def test_delete_removes_the_document_and_its_chunks(any_store, embedder):
    doc = any_store.add_document("a.md", chunks(embedder, "text"))

    assert any_store.delete_document(doc.id) is True
    assert any_store.delete_document(doc.id) is False
    assert any_store.list_documents() == []
    assert any_store.search(embedder.embed_query("text"), 5) == []


def test_list_shows_the_newest_first(any_store, embedder):
    any_store.add_document("first.md", chunks(embedder, "a"))
    any_store.add_document("second.md", chunks(embedder, "b"))
    assert [d.filename for d in any_store.list_documents()] == ["second.md", "first.md"]


@pytest.mark.skipif(not DB_URL, reason="TEST_DATABASE_URL not set")
def test_a_different_embedding_size_is_refused_with_a_clear_message():
    import psycopg

    with psycopg.connect(DB_URL) as conn:
        conn.execute("DROP TABLE IF EXISTS chunks, documents CASCADE")
    PgVectorStore(DB_URL, 16)
    with pytest.raises(RuntimeError, match="16-dimension"):
        PgVectorStore(DB_URL, 32)
