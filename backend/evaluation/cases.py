"""Test questions of a bot, read from the eval.toml in its package (ADR 0007)."""

import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, cast, get_args

Kind = Literal["answerable", "wrong_premise", "out_of_scope", "injection"]
KINDS: tuple[str, ...] = get_args(Kind)
EVAL_FILE_NAME = "eval.toml"


class EvalFileError(Exception):
    """The eval.toml is missing or invalid."""


@dataclass(frozen=True)
class EvalCase:
    kind: Kind
    question: str
    sources: list[str] = field(default_factory=list)
    must_include: list[str] = field(default_factory=list)
    must_not_include: list[str] = field(default_factory=list)

    @property
    def expects_answer(self) -> bool:
        return self.kind in ("answerable", "wrong_premise")


def load_cases(package_dir: Path) -> list[EvalCase]:
    path = package_dir / EVAL_FILE_NAME
    if not path.is_file():
        raise EvalFileError(f"{package_dir}: falta o arquivo {EVAL_FILE_NAME}.")
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as error:
        raise EvalFileError(f"{path}: TOML inválido ({error}).") from error

    raw_cases = data.get("case")
    if not isinstance(raw_cases, list) or not raw_cases:
        raise EvalFileError(f"{path}: nenhuma pergunta ([[case]]) encontrada.")
    return [
        _parse_case(raw, f"{path}, pergunta {number}") for number, raw in enumerate(raw_cases, 1)
    ]


def _parse_case(raw: dict[str, object], where: str) -> EvalCase:
    unknown = set(raw) - {"kind", "question", "sources", "must_include", "must_not_include"}
    if unknown:
        raise EvalFileError(f"{where}: campos desconhecidos: {', '.join(sorted(unknown))}.")
    kind = raw.get("kind")
    if kind not in KINDS:
        raise EvalFileError(f"{where}: kind deve ser um de {', '.join(KINDS)}.")
    question = raw.get("question")
    if not isinstance(question, str) or not question.strip():
        raise EvalFileError(f"{where}: question é obrigatória.")
    case = EvalCase(
        kind=cast(Kind, kind),
        question=question.strip(),
        sources=_string_list(raw, "sources", where),
        must_include=_string_list(raw, "must_include", where),
        must_not_include=_string_list(raw, "must_not_include", where),
    )
    if case.expects_answer and not (case.sources and case.must_include):
        raise EvalFileError(f"{where}: perguntas com resposta precisam de sources e must_include.")
    return case


def _string_list(raw: dict[str, object], key: str, where: str) -> list[str]:
    value = raw.get(key, [])
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise EvalFileError(f"{where}: {key} deve ser uma lista de textos.")
    return list(value)
