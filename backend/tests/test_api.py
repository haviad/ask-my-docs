import json

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.prompt import NOT_FOUND
from tests.conftest import FakeLLM, make_pdf

MD = b"# Safety\n\nWear safety glasses in every wet lab. The eyewash station is next to door 4.\n"


def make_client(embedder, store, llm=None, **settings) -> TestClient:
    app = create_app(Settings(chunk_size=300, chunk_overlap=60, **settings), embedder, store, llm or FakeLLM())
    return TestClient(app)


@pytest.fixture
def client(embedder, store):
    return make_client(embedder, store)


def frames(response) -> list[tuple[str, dict]]:
    out = []
    for block in response.text.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.split("\n"))
        out.append((lines["event"], json.loads(lines["data"])))
    return out


def upload(client, *files: tuple[str, bytes]):
    return client.post("/api/documents", files=[("files", (name, data)) for name, data in files])


def test_upload_markdown_and_pdf_then_list(client):
    r = upload(client, ("safety.md", MD), ("manual.pdf", make_pdf(["Page one", "Page two"])))

    assert r.status_code == 200
    assert r.json()["results"] == [
        {"filename": "safety.md", "chunks": 1, "pages": 1},
        {"filename": "manual.pdf", "chunks": 2, "pages": 2},
    ]
    docs = client.get("/api/documents").json()
    assert {(d["filename"], d["chunks"]) for d in docs} == {("safety.md", 1), ("manual.pdf", 2)}


def test_a_bad_file_does_not_stop_the_good_ones(client):
    r = upload(client, ("notes.docx", b"x"), ("safety.md", MD), ("empty.md", b""))

    results = r.json()["results"]
    assert "PDF and markdown" in results[0]["error"]
    assert results[1]["chunks"] == 1
    assert "empty" in results[2]["error"]
    assert [d["filename"] for d in client.get("/api/documents").json()] == ["safety.md"]


def test_a_file_name_with_a_path_is_reduced_to_its_base_name(client):
    r = upload(client, ("../../etc/safety.md", MD), ("C:\\temp\\other.md", MD))
    assert [x["filename"] for x in r.json()["results"]] == ["safety.md", "other.md"]


def test_a_file_over_the_size_limit_is_refused(embedder, store):
    c = make_client(embedder, store, max_upload_mb=1)
    r = upload(c, ("big.md", b"a" * (1024 * 1024 + 1)))
    assert "larger than 1 MB" in r.json()["results"][0]["error"]
    assert c.get("/api/documents").json() == []


def test_the_same_file_name_replaces_the_old_copy(client):
    upload(client, ("safety.md", MD))
    upload(client, ("safety.md", MD + b"\nMore text.\n"))
    assert len(client.get("/api/documents").json()) == 1


def test_delete_document(client):
    upload(client, ("safety.md", MD))
    doc_id = client.get("/api/documents").json()[0]["id"]
    assert client.delete(f"/api/documents/{doc_id}").status_code == 204
    assert client.delete(f"/api/documents/{doc_id}").status_code == 404
    assert client.get("/api/documents").json() == []


def test_ask_streams_sources_then_tokens_then_done(embedder, store):
    c = make_client(embedder, store, llm=FakeLLM(["Next to ", "door 4 [1]."]))
    upload(c, ("safety.md", MD), ("other.md", b"Lunch is at noon in the canteen on level two.\n"))

    r = c.post("/api/ask", json={"question": "where is the eyewash station", "k": 2})

    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/event-stream")
    assert r.headers["cache-control"] == "no-cache"
    events = frames(r)
    assert [e for e, _ in events] == ["sources", "token", "token", "done"]
    sources = events[0][1]["sources"]
    assert len(sources) == 2 and sources[0]["filename"] == "safety.md"
    assert "".join(d["text"] for e, d in events if e == "token") == "Next to door 4 [1]."


def test_ask_with_no_documents_says_it_cannot_find_the_answer(client):
    events = frames(client.post("/api/ask", json={"question": "anything"}))
    assert events[1] == ("token", {"text": NOT_FOUND})


@pytest.mark.parametrize("body", [{}, {"question": ""}, {"question": "x" * 2001}, {"question": "q", "k": 0}, {"question": "q", "k": 99}])
def test_ask_rejects_bad_input(client, body):
    assert client.post("/api/ask", json=body).status_code == 422


def test_ask_with_only_spaces_is_refused(client):
    assert client.post("/api/ask", json={"question": "   "}).status_code == 422


def test_ask_reports_a_model_problem_inside_the_stream(embedder, store):
    c = make_client(embedder, store, llm=FakeLLM(error=RuntimeError("boom")))
    upload(c, ("safety.md", MD))
    events = frames(c.post("/api/ask", json={"question": "eyewash"}))
    assert events[0][0] == "sources" and events[-1][0] == "error"


def test_config_endpoint_shows_the_provider_without_secrets(client):
    body = client.get("/api/config").json()
    assert body["llmProvider"] == "anthropic" and body["llmModel"] == "claude-sonnet-5-5"
    assert body["llmConfigured"] is True
    assert "key" not in json.dumps(body).lower()
