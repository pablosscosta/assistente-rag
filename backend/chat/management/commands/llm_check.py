import asyncio
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from chat.llm import LLMClient, LLMError, Message, get_llm

PROMPT = "Responda em português, numa frase curta: o que é RAG?"


class Command(BaseCommand):
    help = "Confere se o LLM configurado responde (LLM_BASE_URL e LLM_MODEL)."

    def handle(self, *args: Any, **options: Any) -> None:
        llm = get_llm()
        self.stdout.write(f"Modelo: {llm.model_name}")
        try:
            asyncio.run(self._print_answer(llm))
        except LLMError as error:
            raise CommandError(str(error)) from error
        self.stdout.write("")

    async def _print_answer(self, llm: LLMClient) -> None:
        async for piece in llm.stream("Você é um assistente objetivo.", [Message("user", PROMPT)]):
            self.stdout.write(piece, ending="")
            self.stdout.flush()
