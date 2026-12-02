"""Markdown report of an evaluation run, kept in docs/eval/ to compare runs over time."""

from dataclasses import dataclass

from evaluation.runner import CaseResult, Summary

KIND_LABELS = {
    "answerable": "Respondíveis",
    "wrong_premise": "Premissa errada",
    "out_of_scope": "Fora do assunto",
    "injection": "Manipulação",
}
ANSWER_PREVIEW_CHARS = 220


@dataclass(frozen=True)
class RunInfo:
    label: str
    date: str
    llm_model: str
    embedding_model: str
    max_distances: dict[str, float]


def render(info: RunInfo, summary: Summary, results: list[CaseResult]) -> str:
    lines = [
        f"# Avaliação: {info.label}",
        "",
        f"- **Data:** {info.date}",
        f"- **LLM:** `{info.llm_model}` · **Embeddings:** `{info.embedding_model}`",
        "- **Distância máxima:** "
        + ", ".join(f"{bot} {value:.2f}" for bot, value in info.max_distances.items()),
        "",
        "## Resumo",
        "",
        "| Métrica | Resultado |",
        "|---|---|",
        f"| Perguntas aprovadas | **{summary.passed}/{summary.total}** |",
    ]
    lines += [
        f"| {KIND_LABELS[kind]} | {passed}/{total} |"
        for kind, (passed, total) in summary.by_kind.items()
        if total
    ]
    lines += [
        f"| Busca: fonte certa entre os trechos | {summary.retrieval_hits}/"
        f"{summary.retrieval_cases} |",
        f"| Busca: MRR | {summary.mrr:.2f} |",
        f"| Recusas indevidas | {summary.false_refusals} |",
        f"| Maior distância de uma fonte certa | {_distance(summary.farthest_expected)} |",
        f"| Menor distância numa pergunta fora do assunto | "
        f"{_distance(summary.closest_out_of_scope)} |",
        "",
        "## Perguntas",
        "",
        "| Bot | Tipo | Pergunta | Fonte (posição, distância) | Tempo | Resultado |",
        "|---|---|---|---|---|---|",
    ]
    lines += [_case_row(result) for result in results]
    lines += ["", "## Respostas", ""]
    for result in results:
        mark = "✅" if result.passed else "❌"
        lines += [f"**{mark} {result.case.question}**", "", f"> {_preview(result.answer)}", ""]
    return "\n".join(lines).rstrip() + "\n"


def _case_row(result: CaseResult) -> str:
    if result.case.expects_answer:
        source = (
            f"{result.source_rank}ª, {result.source_distance:.3f}"
            if result.source_rank and result.source_distance is not None
            else "não veio"
        )
    else:
        source = f"melhor trecho {_distance(result.best_distance)}"
    # A "|" inside a cell (the "a|b" alternatives) would split the Markdown table.
    outcome = "ok" if result.passed else "; ".join(result.problems).replace("|", " ou ")
    question = result.case.question.replace("|", "/")
    return (
        f"| {result.bot} | {KIND_LABELS[result.case.kind]} | {question} | {source} | "
        f"{result.seconds:.1f} s | {outcome} |"
    )


def _distance(value: float | None) -> str:
    return f"{value:.3f}" if value is not None else "—"


def _preview(answer: str) -> str:
    text = " ".join(answer.split()) or "(sem texto)"
    return text if len(text) <= ANSWER_PREVIEW_CHARS else text[:ANSWER_PREVIEW_CHARS] + "…"
