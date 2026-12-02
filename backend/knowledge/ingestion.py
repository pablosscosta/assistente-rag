"""Load a bot package (bot.json + docs/) into the database, embedding only what changed.

A package is the source of truth for its bot: new and changed files are (re)indexed, unchanged
files are skipped and documents whose file disappeared are removed.
"""

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from django.core.exceptions import ValidationError
from django.db import transaction

from bots.models import DEFAULT_MAX_DISTANCE, Bot
from knowledge.chunking import ChunkDraft, chunk_sections
from knowledge.embeddings import Embedder
from knowledge.models import Chunk, Document
from knowledge.parsing import SUPPORTED_SUFFIXES, parse_file

MANIFEST_NAME = "bot.json"
DOCS_DIR_NAME = "docs"


class BotPackageError(Exception):
    """The package is missing files or has invalid content."""


@dataclass
class IngestionReport:
    bot: Bot
    created: list[str] = field(default_factory=list)
    updated: list[str] = field(default_factory=list)
    unchanged: list[str] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class _PreparedDocument:
    source_path: str
    title: str
    content_hash: str
    drafts: list[ChunkDraft]
    vectors: list[list[float]]


def load_bot_package(package_dir: Path, embedder: Embedder) -> IngestionReport:
    bot = _save_bot(_read_manifest(package_dir))
    report = IngestionReport(bot=bot)
    files = _document_files(package_dir)
    existing = {document.source_path: document for document in bot.documents.all()}

    for path in files:
        source_path = path.relative_to(package_dir).as_posix()
        content_hash = hashlib.sha256(path.read_bytes()).hexdigest()
        current = existing.get(source_path)
        if _is_up_to_date(current, content_hash, embedder.model_name):
            report.unchanged.append(source_path)
            continue
        # Parsing and embedding happen before the transaction: provider calls can be slow.
        prepared = _prepare(path, source_path, content_hash, embedder)
        _store(bot, prepared, embedder.model_name)
        (report.updated if current else report.created).append(source_path)

    present = {path.relative_to(package_dir).as_posix() for path in files}
    for source_path, document in existing.items():
        if source_path not in present:
            document.delete()
            report.removed.append(source_path)
    return report


def _read_manifest(package_dir: Path) -> dict[str, Any]:
    manifest_path = package_dir / MANIFEST_NAME
    if not manifest_path.is_file():
        raise BotPackageError(f"{package_dir}: falta o arquivo {MANIFEST_NAME}.")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise BotPackageError(f"{manifest_path}: JSON inválido ({error}).") from error
    if not isinstance(manifest, dict):
        raise BotPackageError(f"{manifest_path}: o conteúdo deve ser um objeto JSON.")
    unknown = set(manifest) - {
        "slug",
        "name",
        "allowed_origins",
        "max_distance",
        "suggested_questions",
    }
    if unknown:
        raise BotPackageError(
            f"{manifest_path}: campos desconhecidos: {', '.join(sorted(unknown))}."
        )
    return manifest


def _save_bot(manifest: dict[str, Any]) -> Bot:
    bot = Bot.objects.filter(slug=manifest.get("slug")).first() or Bot()
    bot.slug = manifest.get("slug", "")
    bot.name = manifest.get("name", "")
    bot.allowed_origins = manifest.get("allowed_origins", [])
    bot.max_distance = manifest.get("max_distance", DEFAULT_MAX_DISTANCE)
    bot.suggested_questions = manifest.get("suggested_questions", [])
    try:
        bot.full_clean()
    except ValidationError as error:
        raise BotPackageError(f"{MANIFEST_NAME} inválido: {error.message_dict}") from error
    bot.save()
    return bot


def _document_files(package_dir: Path) -> list[Path]:
    docs_dir = package_dir / DOCS_DIR_NAME
    if not docs_dir.is_dir():
        raise BotPackageError(f"{package_dir}: falta a pasta {DOCS_DIR_NAME}/.")
    files = sorted(path for path in docs_dir.rglob("*") if path.is_file())
    unsupported = [path.name for path in files if path.suffix.lower() not in SUPPORTED_SUFFIXES]
    if unsupported:
        raise BotPackageError(
            f"Arquivos em formato não suportado: {', '.join(unsupported)}. "
            f"Use {', '.join(sorted(SUPPORTED_SUFFIXES))}."
        )
    return files


def _is_up_to_date(document: Document | None, content_hash: str, model_name: str) -> bool:
    return (
        document is not None
        and document.content_hash == content_hash
        and document.embedding_model == model_name
    )


def _prepare(
    path: Path, source_path: str, content_hash: str, embedder: Embedder
) -> _PreparedDocument:
    parsed = parse_file(path)
    drafts = chunk_sections(parsed.sections)
    if not drafts:
        raise BotPackageError(f"{source_path}: o documento não tem texto.")
    vectors = embedder.embed_documents([embedding_text(parsed.title, draft) for draft in drafts])
    return _PreparedDocument(source_path, parsed.title, content_hash, drafts, vectors)


def embedding_text(title: str, draft: ChunkDraft) -> str:
    """The document title and section heading give context a short answer lacks on its own."""
    context = " > ".join(part for part in (title, draft.heading) if part)
    return f"{context}\n\n{draft.text}"


@transaction.atomic
def _store(bot: Bot, prepared: _PreparedDocument, model_name: str) -> None:
    document, _ = Document.objects.update_or_create(
        bot=bot,
        source_path=prepared.source_path,
        defaults={
            "title": prepared.title,
            "content_hash": prepared.content_hash,
            "embedding_model": model_name,
        },
    )
    document.chunks.all().delete()
    Chunk.objects.bulk_create(
        Chunk(
            document=document,
            bot=bot,
            position=position,
            heading=draft.heading,
            text=draft.text,
            embedding=vector,
        )
        for position, (draft, vector) in enumerate(
            zip(prepared.drafts, prepared.vectors, strict=True)
        )
    )
