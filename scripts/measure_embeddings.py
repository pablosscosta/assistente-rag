"""Measure memory, speed and a quick pt-BR retrieval signal for embedding candidates.

Each model runs in its own subprocess so peak memory (ru_maxrss) is not shared.
The results are recorded in docs/adr/0004-llm-e-embeddings.md. fastembed is not a project
dependency; install it only to rerun the measurement:

    pip install Django fastembed
    python scripts/measure_embeddings.py [--cache-dir DIR]
"""

# The sample sentences below are data; splitting them across lines would hurt readability.
# ruff: noqa: E501

import argparse
import json
import resource
import subprocess
import sys
import time

CANDIDATES = [
    "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
    "minishlab/potion-multilingual-128M",
    "intfloat/multilingual-e5-small",
]

E5_CUSTOM = "intfloat/multilingual-e5-small"

PASSAGES = [
    "Trocas de livros: aceitamos trocas em até 30 dias com a nota fiscal, desde que o livro esteja sem marcas de uso.",
    "Horário de funcionamento da livraria: de segunda a sábado, das 9h às 20h. Aos domingos abrimos das 14h às 19h.",
    "Frete: entregamos em toda a cidade. Pedidos acima de R$ 150 têm frete grátis; abaixo disso, a taxa é de R$ 12.",
    "Clube de leitura: encontros mensais na última quinta-feira do mês, às 19h. A inscrição é gratuita para clientes.",
    "Encomendas: livros que não estão no estoque podem ser encomendados e chegam em até 15 dias úteis.",
    "Vale-presente: pode ser comprado na loja em qualquer valor e vale por um ano para qualquer produto.",
    "Vacinação: aplicamos vacinas para cães e gatos de segunda a sexta, das 8h às 17h, sem necessidade de agendamento.",
    "Emergência 24 horas: atendemos urgências veterinárias a qualquer hora, inclusive feriados, pelo portão lateral.",
    "Banho e tosa: agende com pelo menos dois dias de antecedência. Cães de grande porte têm horário só pela manhã.",
    "Consultas: a consulta clínica custa R$ 120 e inclui exame físico completo. O retorno em até 15 dias é gratuito.",
    "Castração: o animal deve estar em jejum de 8 horas de comida e 2 horas de água antes da cirurgia.",
    "Internação: visitas aos animais internados são permitidas das 14h às 16h, com no máximo duas pessoas.",
]

QUERIES = [
    ("Posso devolver um livro que ganhei de presente?", 0),
    ("A loja abre no domingo?", 1),
    ("Quanto custa a entrega?", 2),
    ("Como participo do grupo de leitura?", 3),
    ("Vocês conseguem pedir um livro que está em falta?", 4),
    ("Dá para dar um cartão presente?", 5),
    ("Preciso marcar horário para vacinar meu gato?", 6),
    ("Meu cachorro passou mal de madrugada, vocês atendem?", 7),
    ("Quero dar banho no meu labrador, como faço?", 8),
    ("Qual o preço de uma consulta com o veterinário?", 9),
    ("O que preciso fazer antes de castrar minha cadela?", 10),
    ("Posso visitar meu gato que está internado?", 11),
]


def load_model(name: str, cache_dir: str | None):
    from fastembed import TextEmbedding

    if name == E5_CUSTOM:
        from fastembed.common.model_description import ModelSource, PoolingType

        TextEmbedding.add_custom_model(
            model=E5_CUSTOM,
            pooling=PoolingType.MEAN,
            normalization=True,
            sources=ModelSource(hf=E5_CUSTOM),
            dim=384,
            model_file="onnx/model.onnx",
        )
    return TextEmbedding(model_name=name, cache_dir=cache_dir, threads=1)


def prefixes(name: str) -> tuple[str, str]:
    return ("query: ", "passage: ") if "e5" in name else ("", "")


def max_rss_mb() -> float:
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024


def run_one(name: str, cache_dir: str | None) -> dict:
    import django
    from django.conf import settings

    settings.configure(INSTALLED_APPS=["django.contrib.contenttypes", "django.contrib.auth"])
    django.setup()
    import numpy as np

    baseline = max_rss_mb()
    start = time.perf_counter()
    model = load_model(name, cache_dir)
    load_seconds = time.perf_counter() - start

    query_prefix, passage_prefix = prefixes(name)
    corpus = [passage_prefix + p for p in PASSAGES] * 4 + [passage_prefix + PASSAGES[0]] * 2
    start = time.perf_counter()
    passage_vectors = np.array(list(model.embed(corpus)))[: len(PASSAGES)]
    embed_seconds = time.perf_counter() - start

    query_vectors = np.array(list(model.embed([query_prefix + q for q, _ in QUERIES])))
    passage_vectors /= np.linalg.norm(passage_vectors, axis=1, keepdims=True)
    query_vectors /= np.linalg.norm(query_vectors, axis=1, keepdims=True)
    ranks = []
    for (_, expected), vector in zip(QUERIES, query_vectors, strict=True):
        order = list(np.argsort(-(passage_vectors @ vector)))
        ranks.append(order.index(expected) + 1)

    return {
        "model": name,
        "baseline_rss_mb": round(baseline),
        "peak_rss_mb": round(max_rss_mb()),
        "load_seconds": round(load_seconds, 1),
        "embed_50_passages_seconds": round(embed_seconds, 1),
        "hit_at_1": f"{sum(r == 1 for r in ranks)}/{len(ranks)}",
        "mrr": round(sum(1 / r for r in ranks) / len(ranks), 2),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache-dir")
    parser.add_argument("--only")
    args = parser.parse_args()

    if args.only:
        print(json.dumps(run_one(args.only, args.cache_dir)))
        return

    for name in CANDIDATES:
        command = [sys.executable, __file__, "--only", name]
        if args.cache_dir:
            command += ["--cache-dir", args.cache_dir]
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        if result.returncode != 0:
            print(json.dumps({"model": name, "error": result.stderr.strip().splitlines()[-1]}))
        else:
            print(result.stdout.strip().splitlines()[-1])


if __name__ == "__main__":
    main()
