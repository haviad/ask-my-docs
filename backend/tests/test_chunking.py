import pytest

from app.chunking import chunk_text

PROSE = " ".join(f"Sentence number {i} says something about topic {i % 7}." for i in range(200))


def test_short_text_is_one_chunk():
    assert chunk_text("Just a few words.", 800, 150) == ["Just a few words."]


@pytest.mark.parametrize("text", ["", "   \n\n  "])
def test_blank_text_gives_no_chunks(text):
    assert chunk_text(text) == []


def test_chunks_stay_within_size():
    chunks = chunk_text(PROSE, size=300, overlap=60)
    assert len(chunks) > 5
    assert all(0 < len(c) <= 300 for c in chunks)


def test_chunks_overlap():
    chunks = chunk_text(PROSE, size=300, overlap=60)
    for prev, nxt in zip(chunks, chunks[1:]):
        assert nxt[:25] in prev, "the next chunk must start inside the previous one"


def test_every_word_is_kept():
    chunks = chunk_text(PROSE, size=300, overlap=60)
    kept = set(" ".join(chunks).split())
    assert set(PROSE.split()) <= kept


def test_cut_prefers_a_paragraph_break():
    text = ("a" * 40 + " ") * 6 + "\n\n" + "b " * 100
    first = chunk_text(text, size=300, overlap=20)[0]
    assert set(first.replace(" ", "")) == {"a"}


def test_cut_prefers_a_sentence_end_over_a_space():
    text = "One two three four five six seven. Eight nine ten eleven twelve thirteen."
    # A cut at the last space would end with "Eight". The sentence end comes first.
    assert chunk_text(text, size=42, overlap=5)[0].endswith("seven.")


def test_text_without_spaces_still_makes_progress():
    chunks = chunk_text("x" * 1000, size=100, overlap=10)
    assert len(chunks) >= 10
    assert all(len(c) <= 100 for c in chunks)


@pytest.mark.parametrize("size,overlap", [(0, 0), (100, 100), (100, 150), (100, -1)])
def test_bad_parameters_are_refused(size, overlap):
    with pytest.raises(ValueError):
        chunk_text("text", size, overlap)
