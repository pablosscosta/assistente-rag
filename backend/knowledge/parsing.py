"""Turn a document file into a title and sections, keeping the structure used for citations."""

import re
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PdfReadError

HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
FENCE = re.compile(r"^\s*(```|~~~)")
SUPPORTED_SUFFIXES = frozenset({".md", ".pdf"})


class DocumentParseError(Exception):
    """The file cannot be turned into text (unsupported, corrupt or without text)."""


@dataclass(frozen=True)
class Section:
    heading: str
    text: str


@dataclass(frozen=True)
class ParsedDocument:
    title: str
    sections: list[Section]


def parse_file(path: Path) -> ParsedDocument:
    suffix = path.suffix.lower()
    if suffix == ".md":
        return parse_markdown(path.read_text(encoding="utf-8"), fallback_title=path.stem)
    if suffix == ".pdf":
        return parse_pdf(path.read_bytes(), fallback_title=path.stem)
    raise DocumentParseError(
        f"{path.name}: formato não suportado; use {', '.join(sorted(SUPPORTED_SUFFIXES))}."
    )


def parse_markdown(text: str, fallback_title: str) -> ParsedDocument:
    """Split on headings. The first level-1 heading is the title; deeper ones form the path."""
    title = ""
    path: list[tuple[int, str]] = []
    sections: list[Section] = []
    lines: list[str] = []
    in_fence = False

    def flush() -> None:
        body = "\n".join(lines).strip()
        if body:
            sections.append(Section(heading=" > ".join(name for _, name in path), text=body))
        lines.clear()

    for line in text.splitlines():
        if FENCE.match(line):
            in_fence = not in_fence
        match = None if in_fence else HEADING.match(line)
        if match is None:
            lines.append(line)
            continue
        flush()
        level, name = len(match.group(1)), match.group(2)
        if level == 1 and not title:
            title = name
            continue
        path = [(lvl, heading) for lvl, heading in path if lvl < level] + [(level, name)]
    flush()

    return ParsedDocument(title=title or fallback_title, sections=sections)


def parse_pdf(data: bytes, fallback_title: str) -> ParsedDocument:
    """One section per page, so answers can cite the page."""
    try:
        reader = PdfReader(BytesIO(data))
        pages = [page.extract_text() or "" for page in reader.pages]
        metadata_title = (reader.metadata.title if reader.metadata else None) or ""
    except PdfReadError as error:
        raise DocumentParseError(f"{fallback_title}: PDF inválido ({error}).") from error

    sections = [
        Section(heading=f"Página {number}", text=_normalize_pdf_text(text))
        for number, text in enumerate(pages, start=1)
        if text.strip()
    ]
    if not sections:
        raise DocumentParseError(
            f"{fallback_title}: o PDF não tem texto extraível (pode ser uma imagem escaneada)."
        )
    return ParsedDocument(title=metadata_title.strip() or fallback_title, sections=sections)


def _normalize_pdf_text(text: str) -> str:
    """Join lines broken by the PDF layout, keeping blank lines as paragraph breaks."""
    paragraphs = re.split(r"\n\s*\n", text.strip())
    return "\n\n".join(" ".join(paragraph.split()) for paragraph in paragraphs)
