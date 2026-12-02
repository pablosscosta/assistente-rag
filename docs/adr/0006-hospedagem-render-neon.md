# 0006. API no Render gratuito e banco no Neon gratuito

- **Status:** aceita
- **Data:** 2026-12-01

## Contexto

A demonstração precisa ficar no ar para o portfólio. Os requisitos:

1. **Custo zero de hospedagem**, sem cobrança por acidente.
2. **Banco persistente** com `pgvector` ([ADR 0005](0005-pgvector-no-neon.md)).
3. **Pouca manutenção**, sem recriar nada todo mês.
4. **Fora do Netlify**, cujos créditos gratuitos são compartilhados com o portfólio.

Planos conferidos na documentação oficial em 2026-12-01:

- **Render, plano gratuito:** 512 MB de RAM e 0,1 CPU; o serviço dorme depois de 15 minutos sem acesso e leva cerca de um minuto para acordar; 750 horas por mês, compartilhadas por todos os serviços da conta (serviço dormindo não consome horas); o PostgreSQL gratuito expira em 30 dias.
- **Neon, plano gratuito:** 1 GB de armazenamento e 100 CU-horas por mês por projeto; o banco hiberna depois de 5 minutos sem uso; inclui `pgvector`.

## Decisão

- **Dois serviços no Render** (plano gratuito), descritos em `render.yaml` (Blueprint):
  - **API** (`assistente-rag-api`): ao iniciar, roda as migrações, cria a tabela do cache e o `load_bot` dos pacotes (que só reindexa o que mudou) e sobe o `uvicorn`. A verificação de saúde usa `/api/health`, que não toca no banco.
  - **Site estático** (`assistente-rag-demo`): o `widget.js` e as páginas de demonstração, que **não dormem**.
- **Banco no Neon** (plano gratuito), via `DATABASE_URL`.
- **Segredos** (`DATABASE_URL`, chaves do Groq e do Cloudflare) só no painel do Render, nunca no repositório.

## Alternativas

- **PostgreSQL gratuito do Render:** expira em 30 dias.
- **Fly.io:** não tem mais plano gratuito para contas novas.
- **Railway:** só crédito de teste, sem plano gratuito permanente.
- **Koyeb:** tem plano gratuito, mas os termos atuais não ficaram claros nas fontes consultadas.
- **Netlify:** consumiria os créditos compartilhados com o portfólio.

## Consequências

- **Primeiro acesso lento:** a API e o banco acordam juntos (cerca de um minuto). Como o widget vem do site estático, ele aparece na hora e mostra "Acordando o servidor…" enquanto isso.
- As 750 horas do Render são divididas com os outros projetos da conta; como os serviços dormem quando ninguém usa, isso não deve ser um problema numa demo.
- O plano gratuito do Render não é indicado para produção pelo próprio provedor; serve para demonstração.
