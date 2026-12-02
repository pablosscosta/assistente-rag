import asyncio
from collections.abc import AsyncIterator, Sequence
from io import StringIO
from pathlib import Path

import pytest
from django.core.management import CommandError, call_command

from chat.llm import Message
from conftest import BotPackageFactory, FakeLLM, HashingEmbedder
from knowledge.ingestion import load_bot_package

pytestmark = pytest.mark.django_db

TROCAS = "# Trocas\n\n## Prazo\nTrocas de livros em até trinta dias com nota fiscal."

EVAL = """
[[case]]
kind = "answerable"
question = "trocas de livros com nota fiscal"
sources = ["docs/trocas.md"]
must_include = ["trinta dias"]

[[case]]
kind = "out_of_scope"
question = "previsao do tempo amanha"
"""


@pytest.fixture
def package(
    make_bot_package: BotPackageFactory,
    embedder: HashingEmbedder,
    monkeypatch: pytest.MonkeyPatch,
    llm: FakeLLM,
) -> Path:
    monkeypatch.setattr("evaluation.management.commands.run_eval.get_embedder", lambda: embedder)
    monkeypatch.setattr("evaluation.management.commands.run_eval.get_llm", lambda: llm)
    llm.pieces = ["Em até trinta dias", " com a nota fiscal [1]."]
    manifest = {"slug": "livraria", "name": "Livraria", "max_distance": 0.9}
    package = make_bot_package(
        "livraria",
        docs={"trocas.md": TROCAS},
        manifest=manifest,
    )
    load_bot_package(package, embedder)
    (package / "eval.toml").write_text(EVAL, encoding="utf-8")
    return package


def test_run_eval_answers_every_question_and_writes_the_report(
    package: Path, tmp_path: Path, llm: FakeLLM
) -> None:
    report = tmp_path / "eval" / "base.md"
    output = StringIO()

    call_command(
        "run_eval", str(package), "--label", "base", "--output", str(report), stdout=output
    )

    assert "Aprovadas: 2/2" in output.getvalue()
    assert "busca 1/1" in output.getvalue()
    # The out-of-scope question was refused by distance, without calling the model.
    assert len(llm.calls) == 1
    content = report.read_text(encoding="utf-8")
    assert content.startswith("# Avaliação: base")
    assert "`test-llm`" in content
    assert "| Perguntas aprovadas | **2/2** |" in content
    assert "| livraria | Respondíveis | trocas de livros com nota fiscal | 1ª, " in content


def test_failures_are_listed_in_the_output(package: Path, llm: FakeLLM) -> None:
    llm.pieces = ["Não encontrei essa informação."]
    output = StringIO()

    call_command("run_eval", str(package), stdout=output)

    assert "FALHOU: recusou uma pergunta que os documentos respondem" in output.getvalue()
    assert "Aprovadas: 1/2" in output.getvalue()


def test_bot_must_be_loaded_first(make_bot_package: BotPackageFactory) -> None:
    package = make_bot_package("nao-carregado")

    with pytest.raises(CommandError, match="rode load_bot"):
        call_command("run_eval", str(package), stdout=StringIO())


def test_every_question_of_every_bot_runs_in_the_same_event_loop(
    package: Path,
    make_bot_package: BotPackageFactory,
    embedder: HashingEmbedder,
    llm: FakeLLM,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The real LLM client keeps connections tied to one loop; a loop per question breaks it."""
    loops: list[asyncio.AbstractEventLoop] = []
    original_stream = llm.stream

    def stream_recording_loop(system: str, messages: Sequence[Message]) -> AsyncIterator[str]:
        loops.append(asyncio.get_running_loop())
        return original_stream(system, messages)

    monkeypatch.setattr(llm, "stream", stream_recording_loop)
    other = make_bot_package(
        "outro",
        docs={"trocas.md": TROCAS},
        manifest={"slug": "outro", "name": "Outro", "max_distance": 0.9},
    )
    load_bot_package(other, embedder)
    (other / "eval.toml").write_text(EVAL, encoding="utf-8")

    call_command("run_eval", str(package), str(other), stdout=StringIO())

    assert len(loops) == 2
    assert loops[0] is loops[1]
