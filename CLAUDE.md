# Assistente RAG

Chatbot de IA com RAG (geração aumentada por recuperação), open source e reaproveitável: qualquer site embute o assistente com uma tag `<script>` e ele responde com base nos documentos daquele site, citando as fontes. Uma instância atende vários sites (bots), cada um com os próprios documentos. A demonstração usa **dados fictícios** em domínios diferentes, para mostrar que o assistente se adapta a qualquer site; o acoplamento a um app real (o guia-promocoes) vem numa fase seguinte.

## Stack (planejada)

- **Backend** (`backend/`): Python 3.12, Django 6, Django REST Framework, rodando em ASGI (uvicorn) para responder em streaming (SSE).
- **Banco**: PostgreSQL com `pgvector` (Neon no deploy; Postgres local em desenvolvimento).
- **LLM**: modelo de pesos abertos por uma API compatível com a da OpenAI: Ollama em desenvolvimento, Groq (plano gratuito) na demo. **Embeddings**: modelo aberto multilíngue com `fastembed`, dentro da API (ADR 0004).
- **Widget** (`widget/`): Web Component em TypeScript strict, com Shadow DOM, empacotado pelo Vite em modo biblioteca e servido pela própria API.
- **Testes**: pytest + pytest-django no backend; Vitest + Testing Library no widget.
- **Qualidade**: Ruff no backend; ESLint + Prettier no widget. CI no GitHub Actions.
- **Hospedagem**: API no Render gratuito + banco no Neon gratuito (ADR 0006). Nada no Netlify.

## Organização (planejada)

- `backend/bots`: bots, origens permitidas e chaves.
- `backend/knowledge`: fontes, documentos, trechos (chunks), embeddings e busca.
- `backend/chat`: endpoint de conversa, prompt, citações e limites de uso.
- `backend/evaluation`: conjunto de perguntas de teste e o comando `run_eval`.
- `demo/`: bots e documentos fictícios, e páginas que embutem o widget.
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
