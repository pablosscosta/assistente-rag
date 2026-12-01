# 0005. PostgreSQL + pgvector

- **Status:** aceita
- **Data:** 2026-12-01

## Contexto

Os trechos dos documentos e seus embeddings precisam ser guardados e buscados por similaridade, sempre filtrando pelo bot. Os documentos devem sobreviver a reinícios do servidor.

## Decisão

**PostgreSQL com a extensão `pgvector`**, acessado pelo ORM do Django (`pgvector-python`): campo `VectorField` no trecho, índice HNSW e distância de cosseno. O banco vem de `DATABASE_URL`; no deploy é o Neon ([ADR 0006](0006-hospedagem-render-neon.md)) e, em desenvolvimento, um PostgreSQL local com `pgvector`.

## Alternativas

- **SQLite + `sqlite-vec` no disco efêmero (como o guia-promocoes):** zero infraestrutura, mas seria preciso gerar os embeddings de novo a cada início do servidor.
- **Banco vetorial dedicado (Qdrant Cloud, Chroma):** mais um serviço e uma segunda fonte de verdade, separada dos documentos e dos bots.

## Consequências

- Dados e vetores no mesmo banco: a ingestão de um documento é uma transação só, e o filtro por bot é SQL comum.
- Abre caminho para a busca híbrida (vetor + busca textual em português do próprio PostgreSQL).
- O desenvolvimento local precisa de PostgreSQL com `pgvector` (por exemplo, a imagem `pgvector/pgvector` no Docker).
