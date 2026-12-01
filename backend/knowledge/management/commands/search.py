from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser

from bots.models import Bot
from knowledge.embeddings import EmbeddingError, get_embedder
from knowledge.search import SearchError, search

PREVIEW_CHARS = 200


class Command(BaseCommand):
    help = "Busca os trechos mais próximos de uma pergunta nos documentos de um bot."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("bot", help="Identificador do bot, ex.: livraria")
        parser.add_argument("query", help="Pergunta, ex.: 'posso trocar um livro?'")
        parser.add_argument("--limit", type=int, default=3)

    def handle(self, *args: Any, **options: Any) -> None:
        bot = Bot.objects.filter(slug=options["bot"]).first()
        if bot is None:
            raise CommandError(f"Bot {options['bot']!r} não encontrado; rode load_bot antes.")
        try:
            results = search(bot, options["query"], get_embedder(), limit=options["limit"])
        except (SearchError, EmbeddingError) as error:
            raise CommandError(str(error)) from error

        if not results:
            self.stdout.write("Nenhum trecho encontrado.")
        for rank, result in enumerate(results, start=1):
            location = " > ".join(part for part in (result.document_title, result.heading) if part)
            preview = " ".join(result.text.split())[:PREVIEW_CHARS]
            self.stdout.write(
                self.style.SUCCESS(f"{rank}. {location}")
                + f"  ({result.source_path}, distância {result.distance:.3f})"
            )
            self.stdout.write(f"   {preview}")
