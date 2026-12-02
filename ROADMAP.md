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

**Widget** (pronto)
- [x] Web Component com Shadow DOM, embutido com uma tag `<script>`; `widget.js` sem dependências.
- [x] Resposta em streaming com fontes, avisos de "Pensando…" e "Acordando o servidor…", erros e limites.
- [ ] Servir o `widget.js` pela própria API no deploy (semana 3).

**Demonstração com dados fictícios** (pronto)
- [x] Duas páginas (livraria e clínica) com o mesmo widget e bots diferentes.

**Avaliação**
- Conjunto de perguntas de teste (esperadas, fora do escopo, com premissa errada e tentativas de prompt injection).
- Comando `run_eval`: métricas de busca (acerto nos k primeiros, MRR) e de resposta (cita fonte, recusa quando deve e só quando deve), com relatório em `docs/eval/`.
- Ajustar o prompt, medindo antes e depois, para perguntas com premissa errada: em "a vacina antirrábica é aplicada a partir dos 2 meses?", o modelo local respondeu "Não encontrei essa informação. A vacina antirrábica é aplicada a partir dos 4 meses [1]" em vez de corrigir direto ("Não, a partir dos 4 meses [1]"). O prompt hoje não separa "as fontes não tratam do assunto" de "as fontes contradizem a pergunta".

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
