from app.prompt import NOT_FOUND
from app.rag import answer_events, ingest
from app.config import ConfigError
from tests.conftest import FakeLLM, make_pdf

MANUAL = (
    "# Halcyon manual\n\nCalibrate the reader every 30 days with the blue reference plate.\n\n"
    "Error code E42 means the lid is open.\n\n" + "Filler sentence about nothing in particular. " * 60
)


def test_ingest_stores_chunks_with_filename_and_page(embedder, store):
    result = ingest("r.pdf", make_pdf(["Page one is about apples", "Page two is about oranges"]), embedder, store, 800, 150)

    assert (result.filename, result.chunks, result.pages) == ("r.pdf", 2, 2)
    hit = store.search(embedder.embed_query("oranges"), 1)[0]
    assert (hit.filename, hit.page) == ("r.pdf", 2)


def test_ingest_makes_overlapping_chunks_from_long_text(embedder, store):
    result = ingest("m.md", MANUAL.encode(), embedder, store, 300, 60)
    assert result.chunks > 3 and result.pages == 1
    assert store.list_documents()[0].chunks == result.chunks


def test_answer_with_no_documents_does_not_call_the_model(embedder, store):
    llm = FakeLLM()
    events = list(answer_events("anything?", 5, embedder, store, llm))

    assert [e for e, _ in events] == ["sources", "token", "done"]
    assert events[0][1] == {"sources": []}
    assert events[1][1] == {"text": NOT_FOUND}
    assert llm.calls == []


def test_answer_sends_sources_before_tokens_and_ends_with_done(embedder, store):
    ingest("m.md", MANUAL.encode(), embedder, store, 300, 60)
    llm = FakeLLM(["Every ", "30 days [1]."])

    events = list(answer_events("how often to calibrate the reader", 3, embedder, store, llm))

    names = [e for e, _ in events]
    assert names[0] == "sources" and names[-1] == "done"
    assert names[1:-1] == ["token", "token"]
    sources = events[0][1]["sources"]
    assert [s["n"] for s in sources] == [1, 2, 3]
    assert "calibrate" in sources[0]["text"].lower()
    assert sources[0]["filename"] == "m.md" and sources[0]["page"] is None
    assert "".join(d["text"] for e, d in events if e == "token") == "Every 30 days [1]."


def test_the_prompt_holds_the_passages_and_the_question_only(embedder, store):
    ingest("m.md", MANUAL.encode(), embedder, store, 300, 60)
    llm = FakeLLM()
    list(answer_events("what does E42 mean", 2, embedder, store, llm))

    system, user = llm.calls[0]
    assert "only the numbered passages" in system
    assert '<passage n="1" source="m.md">' in user and user.endswith("Question: what does E42 mean")


def test_a_model_failure_becomes_an_error_event(embedder, store):
    ingest("m.md", MANUAL.encode(), embedder, store, 300, 60)

    events = list(answer_events("calibrate", 2, embedder, store, FakeLLM(error=RuntimeError("boom"))))

    assert events[-1][0] == "error"
    assert "RuntimeError" in events[-1][1]["message"]
    assert "boom" not in events[-1][1]["message"]
    assert "done" not in [e for e, _ in events]


def test_a_config_problem_is_shown_as_it_is_written(embedder, store):
    ingest("m.md", MANUAL.encode(), embedder, store, 300, 60)

    events = list(answer_events("calibrate", 2, embedder, store, FakeLLM(error=ConfigError("Set ANTHROPIC_API_KEY."))))

    assert events[-1] == ("error", {"message": "Set ANTHROPIC_API_KEY."})
