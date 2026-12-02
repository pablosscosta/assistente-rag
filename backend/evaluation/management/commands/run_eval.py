import json
from datetime import date
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser

from bots.models import Bot
from chat.conversation import ChatLimits
from chat.llm import get_llm
from evaluation.cases import EvalFileError, load_cases
from evaluation.report import RunInfo, render
from evaluation.runner import BotCases, CaseResult, evaluate, summarize
from knowledge.embeddings import get_embedder


class Command(BaseCommand):
    help = (
        "Roda as perguntas de teste (eval.toml) dos pacotes com o LLM e os embeddings "
        "configurados e gera um relatório (ADR 0007). Usa o modelo de verdade: não roda no CI."
    )

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("packages", nargs="+", type=Path, help="Ex.: ../demo/bots/livraria")
        parser.add_argument("--label", default="avaliação", help="Nome da rodada no relatório.")
        parser.add_argument("--output", type=Path, help="Arquivo Markdown do relatório.")

    def handle(self, *args: Any, **options: Any) -> None:
        embedder, llm, limits = get_embedder(), get_llm(), ChatLimits.from_settings()
        runs: list[BotCases] = []
        for package in options["packages"]:
            bot = self._bot_for(package)
            try:
                runs.append(BotCases(bot, load_cases(package)))
            except EvalFileError as error:
                raise CommandError(str(error)) from error
            self.stdout.write(f"{bot.slug}: {len(runs[-1].cases)} perguntas")

        results = evaluate(runs, embedder, llm, limits, on_result=self._print_result)
        summary = summarize(results)
        self.stdout.write(
            self.style.SUCCESS(f"Aprovadas: {summary.passed}/{summary.total}")
            + f" · busca {summary.retrieval_hits}/{summary.retrieval_cases}"
            f" · MRR {summary.mrr:.2f} · recusas indevidas {summary.false_refusals}"
        )

        if options["output"]:
            info = RunInfo(
                label=options["label"],
                date=date.today().isoformat(),
                llm_model=llm.model_name,
                embedding_model=embedder.model_name,
                max_distances={run.bot.slug: run.bot.max_distance for run in runs},
            )
            output: Path = options["output"]
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(render(info, summary, results), encoding="utf-8")
            self.stdout.write(f"Relatório: {output}")

    def _print_result(self, result: CaseResult) -> None:
        mark = "ok" if result.passed else "FALHOU: " + "; ".join(result.problems)
        self.stdout.write(
            f"  [{result.seconds:5.1f}s] {result.bot}: {result.case.question} → {mark}"
        )

    def _bot_for(self, package: Path) -> Bot:
        try:
            slug = json.loads((package / "bot.json").read_text(encoding="utf-8"))["slug"]
        except (OSError, json.JSONDecodeError, KeyError) as error:
            raise CommandError(f"{package}: bot.json ausente ou sem slug.") from error
        bot = Bot.objects.filter(slug=slug).first()
        if bot is None:
            raise CommandError(f"Bot {slug!r} não está no banco; rode load_bot {package} antes.")
        return bot
