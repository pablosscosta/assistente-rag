# Assistente RAG

Chatbot de IA open source que qualquer site embute com uma tag `<script>`: ele responde perguntas com base nos documentos daquele site, cita as fontes e recusa o que estiver fora do assunto.

[![Backend](https://github.com/pablosscosta/assistente-rag/actions/workflows/backend.yml/badge.svg)](https://github.com/pablosscosta/assistente-rag/actions/workflows/backend.yml)
[![Licença: MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-blue.svg)](LICENSE)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-6-092E20?logo=django&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-pgvector-4169E1?logo=postgresql&logoColor=white)

## Demonstração

O projeto está em construção e ainda não tem deploy. Hoje já dá para carregar documentos e conversar com o assistente pela API, na sua máquina: veja [Como rodar localmente](#como-rodar-localmente). O widget embutível é a próxima etapa do [ROADMAP](ROADMAP.md).

A demonstração usa **dados fictícios** de dois sites de assuntos bem diferentes, uma livraria e uma clínica veterinária ([`demo/bots`](demo/bots/)), para mostrar que o mesmo assistente se adapta a qualquer site.

## Funcionalidades

**Visitante (pela API; o widget vem a seguir)**
- `POST /api/bots/<slug>/chat`: resposta em streaming (Server-Sent Events), com as fontes numeradas e citadas no texto como `[1]`.
- Pergunta sem resposta nos documentos é recusada na hora, sem chamar o modelo: "Não encontrei essa informação nos documentos de…".
- Perguntas de seguimento ("e para gatos?") usam a conversa anterior, enviada pelo cliente; o servidor não guarda conversas.
- Limites de uso: perguntas por minuto por visitante e teto diário por bot; só os sites cadastrados no bot podem usá-lo pelo navegador.

**Operador da instância**
- Pacote por bot: `bot.json` (nome, sites permitidos e distância máxima para considerar um trecho relevante) e uma pasta `docs/` com arquivos Markdown e PDF.
- `load_bot`: carrega o pacote, divide os documentos em trechos por seção, gera os embeddings e indexa só o que mudou; documentos removidos do pacote saem do índice.
- `search`: busca semântica nos documentos de um bot, mostrando o documento e a seção de cada trecho.
- `llm_check`: confere se o modelo de linguagem configurado responde.
- Admin do Django para bots e documentos.

## Tecnologias

| Camada | Tecnologia | Por quê |
|---|---|---|
| API | Django 6 em ASGI (`uvicorn`) | Admin pronto para gerenciar bots e documentos, ORM com suporte ao `pgvector` e respostas em streaming com views assíncronas ([ADR 0003](docs/adr/0003-stack-django.md), [ADR 0009](docs/adr/0009-api-de-conversa.md)). |
| Respostas | LLM de pesos abertos (Ollama local, Groq na demo) | Sem custo e sem depender de um fornecedor: o mesmo código fala com qualquer provedor compatível com a API da OpenAI ([ADR 0004](docs/adr/0004-llm-e-embeddings.md)). |
| Embeddings | `bge-m3`, aberto e multilíngue (Ollama local, Cloudflare Workers AI na demo) | Mesmo modelo nos dois ambientes, pelo mesmo tipo de cliente; rodar dentro da API não cabe na hospedagem gratuita ([ADR 0004](docs/adr/0004-llm-e-embeddings.md)). |
| Busca | PostgreSQL + `pgvector` (índice HNSW) | Dados e vetores no mesmo banco, com filtro por bot em SQL ([ADR 0005](docs/adr/0005-pgvector-no-neon.md)). |
| Testes | pytest + pytest-django | Embeddings e LLM falsos: nenhum teste depende de modelo ou de rede. |
| Qualidade | Ruff, GitHub Actions | Lint, formatação, checks do Django e testes em todo PR, com PostgreSQL + pgvector no CI. |

## Arquitetura

```mermaid
flowchart LR
    visitante([Visitante]) -- pergunta --> api[API Django]
    api -- resposta em streaming --> visitante
    operador([Operador]) -- load_bot --> api
    api -- textos --> emb[Embeddings: bge-m3]
    api -- trechos e vetores --> db[(PostgreSQL + pgvector)]
    api -- pergunta + trechos --> llm[LLM aberto]
```

O `load_bot` lê o pacote de um bot, divide cada documento em trechos por seção ([ADR 0008](docs/adr/0008-divisao-em-trechos.md)) e grava os trechos com seus vetores no PostgreSQL. Na conversa, a API transforma a pergunta em vetor e busca os trechos mais próximos **daquele bot**: uma única função faz toda busca e exige o bot, para um site nunca ver os documentos de outro ([ADR 0002](docs/adr/0002-varios-bots-por-instancia.md)). Se nenhum trecho estiver perto o bastante, a API recusa sem chamar o modelo; senão, manda só esses trechos ao LLM e repassa a resposta enquanto ela é escrita ([ADR 0009](docs/adr/0009-api-de-conversa.md)).

## Como rodar localmente

Pré-requisitos: Python 3.12, Docker e [Ollama](https://ollama.com).

```bash
docker compose up -d
```

```bash
ollama pull bge-m3
```

```bash
ollama pull qwen3:4b
```

```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
```

Troque o `DJANGO_SECRET_KEY` no `.env` (as demais variáveis já apontam para o Docker e o Ollama locais; veja os comentários em [`backend/.env.example`](backend/.env.example) para usar Cloudflare e Groq). Depois:

```bash
python manage.py migrate
python manage.py createcachetable
python manage.py load_bot ../demo/bots/livraria
python manage.py load_bot ../demo/bots/clinica
python manage.py search livraria "posso trocar um livro que ganhei de presente?"
python manage.py llm_check
```

Para conversar pela API, suba o servidor ASGI (o `runserver` não envia o streaming aos poucos) e, em outro terminal, faça uma pergunta:

```bash
uvicorn assistente_rag.asgi:application --port 8000
```

```bash
curl -N -X POST localhost:8000/api/bots/livraria/chat -H 'Content-Type: application/json' -d '{"question": "Ganhei um livro de presente, posso trocar?"}'
```

## Testes

```bash
cd backend
pytest
ruff check . && ruff format --check .
```

Os testes precisam do PostgreSQL do `docker compose` e cobrem:
- **leitura de documentos:** títulos e seções do Markdown, páginas e título do PDF, PDFs sem texto ou corrompidos;
- **divisão em trechos:** seções curtas inteiras, seções longas por parágrafo com sobreposição;
- **ingestão:** criação, reindexação só do que mudou, remoção, troca de modelo de embeddings e pacotes inválidos;
- **busca:** ordenação por similaridade, isolamento entre bots e recusa de vetores de outro modelo;
- **clientes de embeddings e LLM:** lotes, ordem, dimensões e erros do provedor, com APIs simuladas;
- **conversa:** validação da pergunta e do histórico, ordem dos eventos SSE, recusa sem chamar o modelo, documentos tratados como dados no prompt, falha do modelo, CORS por bot, limites por minuto e por dia, e IP atrás de proxy;
- **comandos** `load_bot`, `search` e `llm_check`.

O CI roda em PRs e pushes na `main` que mudam o `backend/`.

## Decisões e aprendizados

- **Medir antes de decidir:** a ideia era gerar os embeddings dentro da API, mas a medição mostrou que nenhum modelo multilíngue cabe nos 512 MB da hospedagem gratuita (o menor ocupou 531 MB só carregado). O vocabulário multilíngue é o que pesa. O mesmo modelo aberto passou a ser servido por um provedor ([ADR 0004](docs/adr/0004-llm-e-embeddings.md)).
- **Trechos por seção, com contexto:** FAQs já vêm divididos por assunto, e o título da seção entra no vetor, porque uma resposta curta sozinha não diz do que trata ([ADR 0008](docs/adr/0008-divisao-em-trechos.md)).
- **Isolamento entre bots por construção:** o bot fica repetido em cada trecho e toda busca passa por uma função que o exige; há testes que tentam buscar o assunto de um bot no outro ([ADR 0002](docs/adr/0002-varios-bots-por-instancia.md)).
- **Streaming de verdade exige código assíncrono:** sob ASGI, o Django lê um iterador síncrono inteiro antes de enviar; por isso a conversa usa uma view assíncrona com `AsyncOpenAI`, e o `runserver` (WSGI) não serve para testá-la ([ADR 0009](docs/adr/0009-api-de-conversa.md)).
- **Recusar antes de chamar o modelo:** se nenhum trecho estiver perto o bastante da pergunta, a resposta "não encontrei" sai na hora; o modelo não tem chance de inventar e a cota gratuita não é gasta ([ADR 0009](docs/adr/0009-api-de-conversa.md)).

Todas as decisões estão em [docs/adr](docs/adr/).

## Próximos passos

O widget e as páginas de demonstração, a avaliação com perguntas de teste e o deploy estão no [ROADMAP](ROADMAP.md).

## Licença

[MIT](LICENSE).

## Autor

**Pablo Costa**

[![LinkedIn](https://img.shields.io/badge/LinkedIn-pablosilva013-0A66C2)](https://www.linkedin.com/in/pablosilva013)
[![GitHub](https://img.shields.io/badge/GitHub-pablosscosta-181717?logo=github&logoColor=white)](https://github.com/pablosscosta)
[![Portfólio](https://img.shields.io/badge/Portf%C3%B3lio-acessar-0F766E?logo=netlify&logoColor=white)](https://portfolio-pablosscosta.netlify.app/)
