"""File bytes to pages of text."""

import io
from dataclasses import dataclass
from pathlib import PurePath

from pypdf import PdfReader
from pypdf.errors import PyPdfError


class UnsupportedFile(ValueError):
    """The file cannot be used. The message is safe to show to the user."""


@dataclass(frozen=True)
class Page:
    text: str
    number: int | None  # 1-based page for PDF, None for markdown


MARKDOWN = {".md", ".markdown"}


def parse(filename: str, data: bytes) -> list[Page]:
    ext = PurePath(filename).suffix.lower()
    if ext == ".pdf":
        return _pdf(data)
    if ext in MARKDOWN:
        return _markdown(data)
    raise UnsupportedFile("Only PDF and markdown (.md) files are supported.")


def _markdown(data: bytes) -> list[Page]:
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise UnsupportedFile("The file is not UTF-8 text.") from None
    if not text.strip():
        raise UnsupportedFile("The file is empty.")
    return [Page(text, None)]


def _pdf(data: bytes) -> list[Page]:
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted and not reader.decrypt(""):
            raise UnsupportedFile("The PDF is password protected.")
        pages = [Page(text, i) for i, p in enumerate(reader.pages, 1) if (text := (p.extract_text() or "").strip())]
    except UnsupportedFile:
        raise
    except (PyPdfError, ValueError, KeyError, OSError):
        raise UnsupportedFile("The PDF could not be read.") from None
    if not pages:
        raise UnsupportedFile("The PDF has no text. Scanned pages need OCR, which this app does not do.")
    return pages
