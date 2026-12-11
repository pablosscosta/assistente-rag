# Roadmap

## MVP (cerca de 3 semanas)

**Ingestão e busca** (pronto)
- [x] Medição de memória dos embeddings: não cabem na API; `bge-m3` por provedor (ADR 0004).
- [x] Modelos `Bot`, `Document` e `Chunk`, tudo isolado por bot.
- [x] Comando `load_bot` para Markdown e PDF, com divisão em trechos por seção (ADR 0008).
- [x] Busca por similaridade no `pgvector` (índice HNSW) e comando `search`.
- [x] Cliente de LLM compatível com a API da OpenAI e comando `llm_check`.
- [x] Pacotes fictícios de dois bots (livraria e clínica veterinária) e CI do backend.

**Conversa** (pronto)
- [x] `POST /api/bots/<bot>/chat` com resposta em streaming (SSE), view assíncrona em ASGI.
- [x] Resposta só com base nos trechos recuperados, com citação das fontes; recusa sem chamar o modelo quando nenhum trecho passa da distância máxima do bot.
- [x] Histórico enviado pelo cliente, sem guardar conversas.
- [x] Limites: por IP por minuto, teto diário por bot e tamanho máximo da pergunta e do histórico.
- [x] CORS por bot (sem chave pública: ADR 0009).
- [x] Cache de perguntas repetidas, fora do teto diário e mantido quando a API acorda sem mudanças nos documentos.
- [x] Perguntas sugeridas no widget, definidas no `bot.json`.

**Widget** (pronto)
- [x] Web Component com Shadow DOM, embutido com uma tag `<script>`; `widget.js` sem dependências.
- [x] Resposta em streaming com fontes, avisos de "Pensando…" e "Acordando o servidor…", erros e limites.
- [x] `widget.js` e páginas de demonstração publicados num site estático, que não dorme (ADR 0001).

**Demonstração com dados fictícios** (pronto)
- [x] Duas páginas (livraria e clínica) com o mesmo widget e bots diferentes.

**Avaliação** (pronto)
- [x] Perguntas de teste por bot (`eval.toml`): respondíveis, fora do assunto, com premissa errada e tentativas de manipulação.
- [x] Comando `run_eval`: busca (posição, distância, MRR) e resposta (fatos, citação, recusa quando deve e só quando deve), com relatório em `docs/eval/`.
- [x] Prompt ajustado para perguntas com premissa errada ("Não, a partir dos 4 meses [1]"), distância máxima calibrada (0,55) e temperatura baixa: de 29 para 31 de 32 no modelo local (ADR 0007).
- [x] Avaliar os modelos do Groq com as mesmas perguntas e escolher o da demonstração: `gpt-oss-20b`, modelo de produção, com cerca de 290 respostas/dia no plano gratuito (ADR 0004).

**Entrega**
- [x] CI do backend e do widget.
- [x] Preparação do deploy: `render.yaml` (API + site estático), configurações de produção e `/api/health`.
- [x] Deploy no Render + Neon + Groq + Cloudflare: [assistente-rag-demo.onrender.com](https://assistente-rag-demo.onrender.com).
- [x] README com o link da demonstração.
- [ ] Vídeo de demonstração.

## Fase 2: dados ao vivo e acoplamento

- API de ingestão com chave secreta (upsert por `external_id`), para o site enviar os próprios documentos.
- Ferramentas só de leitura declaradas por bot (GET, domínios em lista permitida) para consultar dados que mudam todo dia.
- Acoplar a um app real: o guia-promocoes.
- Avaliar MCP: o app hospedeiro expõe um servidor MCP só de leitura e o assistente o consome.

## Depois

- Busca híbrida: vetor + busca textual em português do PostgreSQL.
- Painel de conversas e de perguntas sem resposta, para melhorar os documentos.
