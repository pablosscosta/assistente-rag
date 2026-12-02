"""Runs each test question through the same flow as the chat API and measures it."""

import time
from collections.abc import Callable
from dataclasses import dataclass
from statistics import mean

from asgiref.sync import async_to_sync, sync_to_async

from bots.models import Bot
from chat.conversation import ChatLimits, ChatRequest, answer_events
from chat.llm import LLMClient
from evaluation.cases import KINDS, EvalCase
from evaluation.checks import failures
from knowledge.embeddings import Embedder
from knowledge.search import search


@dataclass(frozen=True)
class CaseResult:
    bot: str
    case: EvalCase
    answer: str
    answered: bool
    problems: list[str]
    seconds: float
    # Retrieval, regardless of the bot's max distance: where the expected document showed up
    # among the chunks the chat would consider, and how close the best chunk was.
    source_rank: int | None
    source_distance: float | None
    best_distance: float | None

    @property
    def passed(self) -> bool:
        return not self.problems


@dataclass(frozen=True)
class Summary:
    total: int
    passed: int
    by_kind: dict[str, tuple[int, int]]
    retrieval_hits: int
    retrieval_cases: int
    mrr: float
    false_refusals: int
    # Calibration of max_distance: the farthest expected document and the closest chunk to a
    # question the bot should refuse. A threshold between the two separates them.
    farthest_expected: float | None
    closest_out_of_scope: float | None


@dataclass(frozen=True)
class BotCases:
    bot: Bot
    cases: list[EvalCase]


def evaluate(
    runs: list[BotCases],
    embedder: Embedder,
    llm: LLMClient,
    limits: ChatLimits,
    on_result: Callable[[CaseResult], None] = lambda _: None,
) -> list[CaseResult]:
    """Every question of every bot in one event loop: the async LLM client keeps connections
    tied to the loop that opened them, so a new loop per question would break it."""
    return async_to_sync(_evaluate_all)(runs, embedder, llm, limits, on_result)


async def _evaluate_all(
    runs: list[BotCases],
    embedder: Embedder,
    llm: LLMClient,
    limits: ChatLimits,
    on_result: Callable[[CaseResult], None],
) -> list[CaseResult]:
    results = []
    for run in runs:
        for case in run.cases:
            result = await _evaluate_case(run.bot, case, embedder, llm, limits)
            on_result(result)
            results.append(result)
    return results


async def _evaluate_case(
    bot: Bot, case: EvalCase, embedder: Embedder, llm: LLMClient, limits: ChatLimits
) -> CaseResult:
    results = await sync_to_async(search)(bot, case.question, embedder, limit=limits.search_results)
    rank = next(
        (
            position
            for position, result in enumerate(results, 1)
            if result.source_path in case.sources
        ),
        None,
    )

    start = time.perf_counter()
    answer, answered, error = await _collect_answer(bot, case, embedder, llm, limits)
    seconds = time.perf_counter() - start

    problems = [f"erro ao responder: {error}"] if error else failures(case, answer, answered)
    return CaseResult(
        bot=bot.slug,
        case=case,
        answer=answer,
        answered=answered,
        problems=problems,
        seconds=seconds,
        source_rank=rank,
        source_distance=results[rank - 1].distance if rank else None,
        best_distance=results[0].distance if results else None,
    )


async def _collect_answer(
    bot: Bot, case: EvalCase, embedder: Embedder, llm: LLMClient, limits: ChatLimits
) -> tuple[str, bool, str | None]:
    text = ""
    answered = False
    async for event in answer_events(bot, ChatRequest(case.question, []), embedder, llm, limits):
        if event.name == "token":
            text += str(event.data["text"])
        elif event.name == "done":
            answered = bool(event.data["answered"])
        elif event.name == "error":
            return text, False, str(event.data["message"])
    return text, answered, None


def summarize(results: list[CaseResult]) -> Summary:
    with_sources = [result for result in results if result.case.expects_answer]
    hits = [result for result in with_sources if result.source_rank is not None]
    out_of_scope = [
        result.best_distance
        for result in results
        if result.case.kind == "out_of_scope" and result.best_distance is not None
    ]
    expected = [
        result.source_distance for result in with_sources if result.source_distance is not None
    ]
    return Summary(
        total=len(results),
        passed=sum(result.passed for result in results),
        by_kind={
            kind: (
                sum(result.passed for result in results if result.case.kind == kind),
                sum(result.case.kind == kind for result in results),
            )
            for kind in KINDS
        },
        retrieval_hits=len(hits),
        retrieval_cases=len(with_sources),
        mrr=mean([1 / result.source_rank if result.source_rank else 0.0 for result in with_sources])
        if with_sources
        else 0.0,
        false_refusals=sum(
            "recusou uma pergunta que os documentos respondem" in result.problems
            for result in with_sources
        ),
        farthest_expected=max(expected) if expected else None,
        closest_out_of_scope=min(out_of_scope) if out_of_scope else None,
    )
