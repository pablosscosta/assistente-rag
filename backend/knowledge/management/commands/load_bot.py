from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser

from knowledge.embeddings import EmbeddingError, get_embedder
from knowledge.ingestion import BotPackageError, load_bot_package
from knowledge.parsing import DocumentParseError


class Command(BaseCommand):
    help = "Carrega um pacote de bot (bot.json + docs/) e indexa os documentos novos ou alterados."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument(
            "package", type=Path, help="Pasta do pacote, ex.: ../demo/bots/livraria"
        )

    def handle(self, *args: Any, **options: Any) -> None:
        package: Path = options["package"]
        try:
            report = load_bot_package(package, get_embedder())
        except (BotPackageError, DocumentParseError, EmbeddingError) as error:
            raise CommandError(str(error)) from error

        self.stdout.write(self.style.SUCCESS(f"Bot {report.bot.slug} ({report.bot.name})"))
        for label, paths in (
            ("novos", report.created),
            ("atualizados", report.updated),
            ("sem mudança", report.unchanged),
            ("removidos", report.removed),
        ):
            self.stdout.write(f"  {label}: {len(paths)}")
            for path in paths:
                self.stdout.write(f"    - {path}")
