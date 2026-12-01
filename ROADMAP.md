# Roadmap

## MVP (cerca de 3 semanas)

**Ingestão e busca**
- Modelos `Bot`, `Source`, `Document` e `Chunk`, tudo isolado por bot.
- Comando `ingest` para Markdown e PDF; divisão em trechos com sobreposição.
- Primeiro, medir se o modelo de embeddings (`fastembed`) cabe nos 512 MB do Render junto com o Django.
- Embeddings com modelo aberto e busca por similaridade no `pgvector` (índice HNSW).
- Cliente de LLM compatível com a API da OpenAI, configurado para Ollama (local) ou Groq (demo).

**Conversa**
- `POST /api/bots/<bot>/chat` com resposta em streaming (SSE).
- Resposta só com base nos trechos recuperados, com citação das fontes; recusa fora do escopo.
- Limites: por IP, teto diário global, tamanho máximo da pergunta e cache de perguntas idênticas.
- CORS e chave pública por bot.

**Widget**
- Web Component com Shadow DOM, embutido com uma tag `<script>`.
- Aviso de "acordando o servidor" quando a API demora.

**Demonstração com dados fictícios**
- Dois bots de domínios diferentes, cada um com seus documentos fictícios.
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
