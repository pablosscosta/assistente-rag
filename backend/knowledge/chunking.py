"""Split sections into chunks small enough to retrieve and quote (ADR 0008).

Sections are the unit: a FAQ answer stays whole. Only a section longer than the limit is split,
on paragraph boundaries, repeating the last paragraph of a chunk at the start of the next.
"""

import re
from dataclasses import dataclass

from knowledge.parsing import Section

MAX_CHUNK_CHARS = 1500
PARAGRAPH_BREAK = re.compile(r"\n\s*\n")


@dataclass(frozen=True)
class ChunkDraft:
    heading: str
    text: str


def chunk_sections(sections: list[Section], max_chars: int = MAX_CHUNK_CHARS) -> list[ChunkDraft]:
    return [
        ChunkDraft(heading=section.heading, text=text)
        for section in sections
        for text in _split_text(section.text, max_chars)
    ]


def _split_text(text: str, max_chars: int) -> list[str]:
    if len(text) <= max_chars:
        return [text]

    paragraphs = [
        piece
        for paragraph in PARAGRAPH_BREAK.split(text)
        for piece in _split_long_paragraph(paragraph.strip(), max_chars)
        if piece
    ]
    chunks: list[str] = []
    current: list[str] = []
    for paragraph in paragraphs:
        if current and len("\n\n".join([*current, paragraph])) > max_chars:
            chunks.append("\n\n".join(current))
            overlap = current[-1]
            fits_with_overlap = len(overlap) + len(paragraph) + 2 <= max_chars
            current = [overlap] if fits_with_overlap else []
        current.append(paragraph)
    if current:
        chunks.append("\n\n".join(current))
    return chunks


def _split_long_paragraph(paragraph: str, max_chars: int) -> list[str]:
    """Last resort for a single paragraph over the limit: cut between words."""
    if len(paragraph) <= max_chars:
        return [paragraph]
    pieces: list[str] = []
    current = ""
    for word in paragraph.split():
        candidate = f"{current} {word}".strip()
        if len(candidate) > max_chars and current:
            pieces.append(current)
            candidate = word
        current = candidate
    if current:
        pieces.append(current)
    return pieces
