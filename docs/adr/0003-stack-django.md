# 0003. Django + DRF em ASGI

- **Status:** aceita
- **Data:** 2026-12-01

> **Revisão (2026-12-01):** o Django REST Framework ficou de fora por enquanto; o endpoint de conversa é um stream assíncrono, que o DRF não facilita ([ADR 0009](0009-api-de-conversa.md)). Ele volta se surgir uma API de cadastro, como a ingestão pela API na fase 2.

## Contexto

A API precisa ingerir documentos, buscar vetores, chamar o modelo e devolver a resposta em streaming. Também é preciso uma tela para o operador cadastrar bots e documentos.

## Decisão

**Django 6 + Django REST Framework**, rodando em **ASGI** (uvicorn). A conversa usa uma view assíncrona com `StreamingHttpResponse` em Server-Sent Events. A ingestão no MVP é síncrona, por comando de gerenciamento, sem fila.

## Alternativas

- **FastAPI:** ótimo para APIs assíncronas, mas o único ganho aqui seria o streaming, que o Django 6 também faz. Perderíamos o admin, as migrações e o ORM com suporte ao `pgvector` (`VectorField`, índice HNSW), que teriam de ser montados à parte.
- **Fila (Celery, RQ) para a ingestão:** desnecessária enquanto os documentos são poucos e a ingestão é feita pelo operador.

## Consequências

- Mesma stack e padrões dos meus outros projetos Python, com o admin pronto para o operador.
- O servidor precisa rodar em ASGI; views síncronas continuam funcionando.
- Se a ingestão ficar lenta (muitos documentos), ela passa para uma fila, com nova ADR.
