import json
import math
import re
import unicodedata
import zlib
from collections.abc import AsyncIterator, Callable, Iterator, Sequence
from pathlib import Path

import pytest
from django.core.cache import cache

from chat.llm import LLMError, Message
from knowledge.models import EMBEDDING_DIMENSIONS


@pytest.fixture(autouse=True)
def _isolated_cache() -> Iterator[None]:
    """Usage-limit counters live in the cache; tests must not share them."""
    cache.clear()
    yield
    cache.clear()


class FakeLLM:
    """Stand-in for a real model: streams a fixed answer and records what it was sent."""

    model_name = "test-llm"

    def __init__(self, pieces: Sequence[str] = ("Resposta", " de teste."), fail: bool = False):
        self.pieces = list(pieces)
        self.fail = fail
        self.calls: list[tuple[str, list[Message]]] = []

    async def stream(self, system: str, messages: Sequence[Message]) -> AsyncIterator[str]:
        self.calls.append((system, list(messages)))
        if self.fail:
            raise LLMError("modelo fora do ar")
        for piece in self.pieces:
            yield piece


@pytest.fixture
def llm() -> FakeLLM:
    return FakeLLM()


class HashingEmbedder:
    """Deterministic stand-in for a real model: texts sharing words get similar vectors."""

    model_name = "test-hashing"

    def __init__(self) -> None:
        self.calls: list[list[str]] = []

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        self.calls.append(list(texts))
        return [self._vector(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vector(text)

    def _vector(self, text: str) -> list[float]:
        vector = [0.0] * EMBEDDING_DIMENSIONS
        # A tiny constant keeps the vector non-zero, which cosine distance requires.
        vector[0] = 1e-3
        for word in re.findall(r"\w+", _strip_accents(text.lower())):
            vector[zlib.crc32(word.encode()) % EMBEDDING_DIMENSIONS] += 1.0
        norm = math.sqrt(sum(value * value for value in vector))
        return [value / norm for value in vector]


def _strip_accents(text: str) -> str:
    return "".join(
        char for char in unicodedata.normalize("NFD", text) if not unicodedata.combining(char)
    )


@pytest.fixture
def embedder() -> HashingEmbedder:
    return HashingEmbedder()


BotPackageFactory = Callable[..., Path]


@pytest.fixture
def make_bot_package(tmp_path: Path) -> BotPackageFactory:
    """Write a bot package (bot.json + docs/) and return its folder."""

    def factory(
        slug: str = "livraria",
        docs: dict[str, str | bytes] | None = None,
        manifest: dict[str, object] | None = None,
    ) -> Path:
        package = tmp_path / slug
        (package / "docs").mkdir(parents=True, exist_ok=True)
        manifest = manifest or {"slug": slug, "name": slug.title(), "allowed_origins": []}
        (package / "bot.json").write_text(json.dumps(manifest), encoding="utf-8")
        for name, content in (docs or {}).items():
            path = package / "docs" / name
            if isinstance(content, bytes):
                path.write_bytes(content)
            else:
                path.write_text(content, encoding="utf-8")
        return package

    return factory


def make_pdf(pages: list[str], title: str = "") -> bytes:
    """A minimal valid PDF with one line of text per page (Helvetica, WinAnsi encoding)."""

    def escape(text: str) -> bytes:
        return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)").encode("cp1252")

    page_ids = [4 + 2 * index for index in range(len(pages))]
    objects: list[bytes] = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [" + b" ".join(b"%d 0 R" % i for i in page_ids) + b"]"
        b" /Count %d >>" % len(pages),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
    ]
    for page_id, text in zip(page_ids, pages, strict=True):
        stream = b"BT /F1 12 Tf 72 720 Td (" + escape(text) + b") Tj ET"
        objects.append(
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792]"
            b" /Resources << /Font << /F1 3 0 R >> >> /Contents %d 0 R >>" % (page_id + 1)
        )
        objects.append(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
    info_id = len(objects) + 1
    objects.append(b"<< /Title (" + escape(title) + b") >>")

    output = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(output))
        output += b"%d 0 obj\n" % number + body + b"\nendobj\n"
    xref = len(output)
    output += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    output += b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
    output += b"trailer\n<< /Size %d /Root 1 0 R /Info %d 0 R >>\n" % (len(objects) + 1, info_id)
    output += b"startxref\n%d\n%%%%EOF\n" % xref
    return bytes(output)
