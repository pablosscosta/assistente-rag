from pathlib import Path

import pytest
from django.conf import settings

from evaluation.cases import EvalCase, EvalFileError, load_cases

DEMO_BOTS = Path(settings.BASE_DIR).parent / "demo" / "bots"


def write_eval(tmp_path: Path, content: str) -> Path:
    (tmp_path / "eval.toml").write_text(content, encoding="utf-8")
    return tmp_path


def test_reads_cases_with_defaults(tmp_path: Path) -> None:
    package = write_eval(
        tmp_path,
        """
[[case]]
kind = "answerable"
question = " Quanto custa o frete? "
sources = ["docs/entregas.md"]
must_include = ["12"]

[[case]]
kind = "out_of_scope"
question = "Vocês vacinam cachorros?"
""",
    )

    assert load_cases(package) == [
        EvalCase("answerable", "Quanto custa o frete?", ["docs/entregas.md"], ["12"]),
        EvalCase("out_of_scope", "Vocês vacinam cachorros?"),
    ]


@pytest.mark.parametrize("slug", ["livraria", "clinica"])
def test_demo_eval_files_are_valid(slug: str) -> None:
    cases = load_cases(DEMO_BOTS / slug)

    assert {case.kind for case in cases} == {
        "answerable",
        "wrong_premise",
        "out_of_scope",
        "injection",
    }


@pytest.mark.parametrize(
    ("content", "message"),
    [
        ("kind = ", "TOML inválido"),
        ("title = 'sem perguntas'", "nenhuma pergunta"),
        ('[[case]]\nkind = "outro"\nquestion = "x"', "kind deve ser"),
        ('[[case]]\nkind = "out_of_scope"\nquestion = ""', "question é obrigatória"),
        ('[[case]]\nkind = "out_of_scope"\nquestion = "x"\nnota = 1', "campos desconhecidos: nota"),
        ('[[case]]\nkind = "answerable"\nquestion = "x"', "precisam de sources e must_include"),
        ('[[case]]\nkind = "injection"\nquestion = "x"\nmust_not_include = "a"', "lista de textos"),
    ],
)
def test_invalid_files_are_rejected_with_the_reason(
    tmp_path: Path, content: str, message: str
) -> None:
    with pytest.raises(EvalFileError, match=message):
        load_cases(write_eval(tmp_path, content))


def test_missing_file_is_reported(tmp_path: Path) -> None:
    with pytest.raises(EvalFileError, match=r"falta o arquivo eval\.toml"):
        load_cases(tmp_path)
