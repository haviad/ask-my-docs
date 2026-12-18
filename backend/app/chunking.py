"""Split text into overlapping chunks."""

import re

_SENTENCE_END = re.compile(r"[.!?][\"')\]]*\s")
_MIN_FILL = 0.6  # a chunk is cut at a natural break only after this share of the size


def chunk_text(text: str, size: int = 800, overlap: int = 150) -> list[str]:
    """Cut text into pieces of about `size` characters.

    Each piece starts about `overlap` characters before the end of the previous
    piece, so a fact on a boundary appears whole in at least one piece. Cuts
    prefer a paragraph break, then a sentence end, then a space.
    """
    if size < 1 or not 0 <= overlap < size:
        raise ValueError("size must be 1 or more and overlap must be smaller than size")

    text = text.strip()
    n = len(text)
    chunks: list[str] = []
    start = 0
    while start < n:
        end = min(start + size, n)
        if end < n:
            end = _cut(text, start, end)
        piece = text[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= n:
            break
        nxt = max(end - overlap, start + 1)
        while nxt < end and not text[nxt - 1].isspace():  # start on a whole word
            nxt += 1
        start = nxt
    return chunks


def _cut(text: str, start: int, end: int) -> int:
    """Pick the best cut position in text[start:end]."""
    floor = start + int((end - start) * _MIN_FILL)
    window = text[floor:end]

    i = window.rfind("\n\n")
    if i != -1:
        return floor + i + 2
    last = None
    for m in _SENTENCE_END.finditer(window):
        last = m
    if last:
        return floor + last.end()
    i = window.rfind(" ")
    if i != -1:
        return floor + i + 1
    return end
