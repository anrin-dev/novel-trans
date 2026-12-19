"""Deterministic paragraph splitting for baseline experiments."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass

_CHAPTER_ID_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*\Z")
_PARAGRAPH_SEPARATOR = re.compile(r"\n[ \t]*\n+")


@dataclass(frozen=True)
class Paragraph:
    paragraph_id: str
    source: str


def split_paragraphs(text: str, chapter_id: str = "sample_ch001") -> list[Paragraph]:
    """Split on blank lines while preserving paragraph wording and order."""
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    if not isinstance(chapter_id, str) or not _CHAPTER_ID_PATTERN.fullmatch(chapter_id):
        raise ValueError("chapter_id must contain only letters, digits, underscores, or hyphens")

    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    blocks = _PARAGRAPH_SEPARATOR.split(normalized)
    sources = [block.strip() for block in blocks if block.strip()]
    return [
        Paragraph(
            paragraph_id=f"{chapter_id}_p{index:04d}",
            source=source,
        )
        for index, source in enumerate(sources, start=1)
    ]


def paragraph_records(text: str, chapter_id: str = "sample_ch001") -> list[dict[str, str]]:
    """Return paragraph records in the JSONL-ready baseline schema."""
    return [asdict(paragraph) for paragraph in split_paragraphs(text, chapter_id)]
