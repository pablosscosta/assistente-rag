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
- [ ] Cache de perguntas idênticas (semana 3).

**Widget**
- Web Component com Shadow DOM, embutido com uma tag `<script>`.
- Aviso de "acordando o servidor" quando a API demora.

**Demonstração com dados fictícios**
- Páginas de demonstração que embutem o widget, mostrando que ele se adapta a qualquer site.

**Avaliação**
- Conjunto de perguntas de teste (esperadas, fora do escopo e tentativas de prompt injection).
- Comando `run_eval`: métricas de busca (acerto nos k primeiros, MRR) e de resposta (cita fonte, recusa quando deve), com relatório em `docs/eval/`.

**Entrega**
- CI (backend e widget), deploy no Render + Neon, README completo.

## Fase 2: dados ao vivo e acoplamento

- API de ingestão com chave secreta (upsert por `external_id`), para o site enviar os próprios documentos.
- Ferramentas só de leitura declaradas por bot (GET, domínios em lista permitida) para consultar dados que mudam todo dia.
- Acoplar a um app real: o guia-promocoes.
- Avaliar MCP: o app hospedeiro expõe um servidor MCP só de leitura e o assistente o consome.

## Depois

- Busca híbrida: vetor + busca textual em português do PostgreSQL.
- Painel de conversas e de perguntas sem resposta, para melhorar os documentos.
