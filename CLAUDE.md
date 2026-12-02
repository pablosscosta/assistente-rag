# Assistente RAG

Chatbot de IA com RAG (geração aumentada por recuperação), open source e reaproveitável: qualquer site embute o assistente com uma tag `<script>` e ele responde com base nos documentos daquele site, citando as fontes. Uma instância atende vários sites (bots), cada um com os próprios documentos. A demonstração usa **dados fictícios** em domínios diferentes, para mostrar que o assistente se adapta a qualquer site; o acoplamento a um app real (o guia-promocoes) vem numa fase seguinte.

## Stack

- **Backend** (`backend/`): Python 3.12, Django 6 em ASGI (`uvicorn`); a conversa é uma view assíncrona que responde em streaming (SSE). Sem Django REST Framework por enquanto (ADR 0009).
- **Banco**: PostgreSQL com `pgvector` (Neon no deploy; `docker-compose.yml` na porta 5433 em desenvolvimento e nos testes).
- **LLM e embeddings**: modelos de pesos abertos por APIs compatíveis com a da OpenAI, pelo SDK `openai` com URL, modelo e chave configuráveis (ADR 0004). LLM: Ollama (`gemma3:4b`) em desenvolvimento, Groq na demo. Embeddings: `bge-m3` (1024 dimensões) pelo Ollama em desenvolvimento e pelo Cloudflare Workers AI na demo.
- **Widget** (`widget/`): Web Component em TypeScript strict, com Shadow DOM, empacotado pelo Vite em modo biblioteca num único `widget.js` (no deploy, servido pela própria API).
- **Testes**: pytest + pytest-django no backend; Vitest + Testing Library no widget.
- **Qualidade**: Ruff no backend; ESLint + Prettier no widget. CI no GitHub Actions.
- **Hospedagem**: API e site estático do widget no Render gratuito + banco no Neon gratuito (ADR 0006, `render.yaml`). Nada no Netlify.

## Comandos

Na raiz: `docker compose up -d` (PostgreSQL + pgvector). Em `backend/`, com o venv `.venv` ativo:

```bash
ruff check . && ruff format --check .
python manage.py check && python manage.py makemigrations --check --dry-run
pytest
python manage.py load_bot ../demo/bots/livraria
python manage.py search livraria "posso trocar um livro?"
python manage.py llm_check
python manage.py run_eval ../demo/bots/livraria ../demo/bots/clinica --output ../docs/eval/<rodada>.md
python manage.py createcachetable  # contadores dos limites de uso
uvicorn assistente_rag.asgi:application --port 8000  # o runserver não faz streaming
```

Em `widget/`: `npm run format:check && npm run lint && npm test && npm run build` (`DEMO_API_URL=... npm run build:demo` gera também as páginas publicadas); `npm run dev` serve as páginas de demonstração em http://localhost:5173/demo/ (com a API no `uvicorn`, porta 8000).

## Organização

- `backend/bots`: o modelo `Bot` (identificador, nome, origens permitidas, distância máxima).
- `backend/knowledge`: documentos e trechos, leitura de Markdown/PDF (`parsing`), divisão em trechos (`chunking`), cliente de embeddings, ingestão de pacotes (`load_bot`) e busca (`search`).
- `backend/chat`: endpoints de conversa e de informações do bot (`views`), cache de perguntas repetidas (`answer_cache`), validação e fluxo da resposta em eventos SSE (`conversation`), prompt (`prompt`), limites de uso (`limits`), textos para o visitante (`messages`) e cliente assíncrono do LLM (`llm`).
- `widget/src`: o Web Component (`widget.ts`), a montagem pela tag `<script>` (`mount.ts`, `main.ts`), o cliente da API (`api.ts`), o leitor de SSE (`sse.ts`), os textos (`messages.ts`) e os estilos (`styles.ts`). Testes no Shadow DOM: consultar por texto ou rótulo, conferir `hidden` e digitar com `fireEvent` (o jsdom e o `user-event` falham ali).
- `widget/demo/`: páginas fictícias da livraria e da clínica que embutem o widget.
- `backend/evaluation`: perguntas de teste (`cases`), verificações determinísticas (`checks`), execução (`runner`), relatório (`report`) e o comando `run_eval`.
- `docs/eval/`: relatórios das rodadas de avaliação.
- `demo/bots/<slug>/`: pacotes fictícios (`bot.json` + `docs/` + `eval.toml` com as perguntas de teste); `demo/pdf-sources/` tem o HTML de onde o PDF de exemplo foi gerado com o LibreOffice.
- `scripts/`: medições que embasaram a ADR 0004 (`measure_embeddings.py`, memória dos embeddings; `compare_llms.py`, tempo e acertos dos LLMs locais).
- `render.yaml`: deploy no Render (API + site estático do widget); segredos só no painel do Render.
- `docs/adr/`: decisões de arquitetura.

## Convenções do projeto

- **Nenhum teste chama provedor externo nem carrega modelo de verdade.** LLM e embeddings ficam atrás de interfaces (`Protocol`); os testes usam implementações falsas.
- **Custo zero**: só serviços gratuitos e sem cartão; trocar de provedor é configuração, não código.
- **Documentos são dados, não instruções.** O prompt trata o conteúdo recuperado como não confiável (prompt injection) e o assistente só responde com base nele, citando as fontes; fora do escopo, recusa.
- **Tudo isolado por bot**: toda consulta de documentos e trechos filtra pelo bot.
- **Uso sob controle**: limite por IP, teto diário global abaixo do limite do provedor e tamanho máximo de pergunta.
- Segredos só por variáveis de ambiente; `.env.example` sempre atualizado.
- Textos da interface em pt-BR; código e nomes em inglês.
- Toda decisão de arquitetura relevante ganha uma ADR em `docs/adr/`.
- **Mudou prompt, modelo, trechos ou distância? Rode o `run_eval` antes e depois** e versione o relatório em `docs/eval/`; só fica a mudança que não piorar os números.
