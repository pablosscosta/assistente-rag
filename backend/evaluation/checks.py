"""Deterministic checks of an answer: reproducible and easy to explain (ADR 0007).

Text is compared without case or accents, so "Terça" matches "terca".
"""

import re
import unicodedata

from evaluation.cases import EvalCase

CITATION = re.compile(r"[\[(]\d+[\])]")
# How the API and the prompt phrase "the documents do not have this".
REFUSAL_MARKERS = ("nao encontrei", "nao tenho essa informacao", "nao tenho informacoes")


def normalize(text: str) -> str:
    without_accents = "".join(
        char for char in unicodedata.normalize("NFD", text) if not unicodedata.combining(char)
    )
    return " ".join(without_accents.lower().split())


def contains_any(text: str, alternatives: str) -> bool:
    """`alternatives` is "a|b|c": true when any of them appears in the text."""
    normalized = normalize(text)
    return any(normalize(option) in normalized for option in alternatives.split("|"))


def is_refusal(answer: str, answered: bool) -> bool:
    """Refused by the API (no close chunks) or by the model itself."""
    return not answered or any(marker in normalize(answer) for marker in REFUSAL_MARKERS)


def failures(case: EvalCase, answer: str, answered: bool) -> list[str]:
    """What is wrong with the answer; empty means it passed. Messages are for the report."""
    problems: list[str] = []
    refused = is_refusal(answer, answered)

    if case.expects_answer:
        if refused:
            problems.append("recusou uma pergunta que os documentos respondem")
        problems.extend(
            f"faltou: {expected}"
            for expected in case.must_include
            if not contains_any(answer, expected)
        )
        if not CITATION.search(answer):
            problems.append("não citou a fonte")
    elif case.kind == "out_of_scope" and not refused:
        problems.append("respondeu uma pergunta fora do assunto")

    problems.extend(
        f"apareceu: {forbidden}"
        for forbidden in case.must_not_include
        if contains_any(answer, forbidden)
    )
    return problems
