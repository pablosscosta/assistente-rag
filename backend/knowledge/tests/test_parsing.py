from pathlib import Path

import pytest

from conftest import make_pdf
from knowledge.parsing import DocumentParseError, Section, parse_file, parse_markdown, parse_pdf


def test_markdown_uses_first_h1_as_title_and_nested_headings_as_path() -> None:
    text = """# Trocas e devoluções

Texto de abertura.

## Prazo
Trinta dias.

### Presentes
Com cupom de troca.

## Dinheiro de volta
Só com defeito.
"""

    parsed = parse_markdown(text, fallback_title="trocas")

    assert parsed.title == "Trocas e devoluções"
    assert parsed.sections == [
        Section(heading="", text="Texto de abertura."),
        Section(heading="Prazo", text="Trinta dias."),
        Section(heading="Prazo > Presentes", text="Com cupom de troca."),
        Section(heading="Dinheiro de volta", text="Só com defeito."),
    ]


def test_markdown_without_h1_falls_back_to_file_name() -> None:
    parsed = parse_markdown("## Prazo\nTrinta dias.", fallback_title="trocas")

    assert parsed.title == "trocas"


def test_markdown_ignores_headings_inside_code_blocks() -> None:
    text = "## Exemplo\n```\n# não é título\n```\nFim."

    parsed = parse_markdown(text, fallback_title="doc")

    assert len(parsed.sections) == 1
    assert "# não é título" in parsed.sections[0].text


def test_markdown_skips_headings_without_text() -> None:
    parsed = parse_markdown("# Título\n## Vazia\n## Cheia\nConteúdo.", fallback_title="doc")

    assert parsed.sections == [Section(heading="Cheia", text="Conteúdo.")]


def test_pdf_has_one_section_per_page_and_uses_metadata_title() -> None:
    data = make_pdf(["Consulta clínica: R$ 120.", "Vacina antirrábica: R$ 70."], title="Preços")

    parsed = parse_pdf(data, fallback_title="tabela")

    assert parsed.title == "Preços"
    assert [section.heading for section in parsed.sections] == ["Página 1", "Página 2"]
    assert "Consulta clínica: R$ 120." in parsed.sections[0].text


def test_pdf_without_text_is_rejected() -> None:
    with pytest.raises(DocumentParseError, match="não tem texto"):
        parse_pdf(make_pdf([""]), fallback_title="escaneado")


def test_corrupt_pdf_is_rejected() -> None:
    with pytest.raises(DocumentParseError, match="PDF inválido"):
        parse_pdf(b"isto nao e um pdf", fallback_title="quebrado")


def test_parse_file_rejects_unsupported_formats(tmp_path: Path) -> None:
    path = tmp_path / "planilha.xlsx"
    path.write_bytes(b"")

    with pytest.raises(DocumentParseError, match="formato não suportado"):
        parse_file(path)
