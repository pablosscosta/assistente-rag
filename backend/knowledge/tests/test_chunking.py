from itertools import pairwise

from knowledge.chunking import ChunkDraft, chunk_sections
from knowledge.parsing import Section


def test_short_sections_become_one_chunk_each() -> None:
    sections = [Section("Prazo", "Trinta dias."), Section("Frete", "Grátis acima de R$ 150.")]

    assert chunk_sections(sections) == [
        ChunkDraft("Prazo", "Trinta dias."),
        ChunkDraft("Frete", "Grátis acima de R$ 150."),
    ]


def test_long_section_is_split_on_paragraphs_with_overlap() -> None:
    paragraphs = [f"Parágrafo {number} " + "x" * 30 for number in range(1, 5)]
    section = Section("Regras", "\n\n".join(paragraphs))

    chunks = chunk_sections([section], max_chars=100)

    assert all(chunk.heading == "Regras" for chunk in chunks)
    assert all(len(chunk.text) <= 100 for chunk in chunks)
    assert len(chunks) > 1
    # The last paragraph of each chunk opens the next one.
    for previous, current in pairwise(chunks):
        assert current.text.startswith(previous.text.split("\n\n")[-1])
    joined = "\n\n".join(chunk.text for chunk in chunks)
    assert all(paragraph in joined for paragraph in paragraphs)


def test_single_paragraph_over_the_limit_is_cut_between_words() -> None:
    section = Section("Longo", " ".join(["palavra"] * 50))

    chunks = chunk_sections([section], max_chars=60)

    assert all(len(chunk.text) <= 60 for chunk in chunks)
    assert sum(chunk.text.count("palavra") for chunk in chunks) >= 50
