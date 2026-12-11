# Assistente RAG

Chatbot de IA open source que qualquer site embute com uma tag `<script>`: ele responde perguntas com base nos documentos daquele site, cita as fontes e recusa o que estiver fora do assunto.

[![Backend](https://github.com/pablosscosta/assistente-rag/actions/workflows/backend.yml/badge.svg)](https://github.com/pablosscosta/assistente-rag/actions/workflows/backend.yml)
[![Widget](https://github.com/pablosscosta/assistente-rag/actions/workflows/widget.yml/badge.svg)](https://github.com/pablosscosta/assistente-rag/actions/workflows/widget.yml)
[![Licença: MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-blue.svg)](LICENSE)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-6-092E20?logo=django&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-pgvector-4169E1?logo=postgresql&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-strict-3178C6?logo=typescript&logoColor=white)

## Demonstração

**Acesse: [assistente-rag-demo.onrender.com](https://assistente-rag-demo.onrender.com)**

A demonstração tem **dois sites fictícios** de assuntos bem diferentes, uma livraria e uma clínica veterinária ([`widget/demo`](widget/demo/)), com documentos também fictícios ([`demo/bots`](demo/bots/)). Os dois usam o mesmo widget, cada um com o seu bot: a livraria responde sobre trocas e entregas, a clínica sobre vacinas e preços, e nenhuma responde sobre o assunto da outra.

Na demonstração publicada, as respostas vêm do `gpt-oss-20b` pelo Groq e levam cerca de 1 segundo. A API usa o plano gratuito do Render e dorme depois de 15 minutos sem acesso: a primeira pergunta depois disso leva cerca de um minuto, e o widget avisa que o servidor está acordando. Para caber no plano gratuito do Groq, cada bot responde até 75 perguntas por dia; as repetidas vêm do cache e não contam.

Rodando na sua máquina ([Como rodar localmente](#como-rodar-localmente)), com o modelo local (`gemma3:4b` na CPU), uma resposta leva cerca de meio minuto. Nos dois casos, as recusas ("não encontrei") saem na hora, porque não chamam o modelo.

## Funcionalidades

**Visitante**
- Widget embutível com uma tag `<script src=".../widget.js" data-bot="loja" data-api="...">`: botão flutuante e painel de conversa, isolados do site com Shadow DOM e com a cor configurável.
- Perguntas sugeridas pelo bot ao abrir o painel, para começar com um clique.
- Resposta chegando aos poucos, com as fontes numeradas e citadas no texto como `[1]`; aviso de "Pensando…" e de "Acordando o servidor…" quando demora.
- API `POST /api/bots/<slug>/chat` em streaming (Server-Sent Events), para quem quiser outra interface.
- Pergunta sem resposta nos documentos é recusada na hora, sem chamar o modelo: "Não encontrei essa informação nos documentos de…".
- Perguntas repetidas são respondidas na hora, do cache, sem chamar o modelo nem gastar o teto diário.
- Perguntas de seguimento ("e para gatos?") usam a conversa anterior, enviada pelo cliente; o servidor não guarda conversas.
- Limites de uso: perguntas por minuto por visitante e teto diário por bot; só os sites cadastrados no bot podem usá-lo pelo navegador.

**Operador da instância**
- Pacote por bot: `bot.json` (nome, sites permitidos, perguntas sugeridas e distância máxima para considerar um trecho relevante) e uma pasta `docs/` com arquivos Markdown e PDF.
- `load_bot`: carrega o pacote, divide os documentos em trechos por seção, gera os embeddings e indexa só o que mudou; documentos removidos do pacote saem do índice.
- `search`: busca semântica nos documentos de um bot, mostrando o documento e a seção de cada trecho.
- `llm_check`: confere se o modelo de linguagem configurado responde.
- `run_eval`: roda as perguntas de teste do bot (`eval.toml`) com o modelo de verdade e gera um relatório em [`docs/eval/`](docs/eval/) com busca, acertos, recusas e calibração da distância máxima.
- Admin do Django para bots e documentos.

## Tecnologias

| Camada | Tecnologia | Por quê |
|---|---|---|
| API | Django 6 em ASGI (`uvicorn`) | Admin pronto para gerenciar bots e documentos, ORM com suporte ao `pgvector` e respostas em streaming com views assíncronas ([ADR 0003](docs/adr/0003-stack-django.md), [ADR 0009](docs/adr/0009-api-de-conversa.md)). |
| Respostas | LLM de pesos abertos (Ollama local, Groq na demo) | Sem custo e sem depender de um fornecedor: o mesmo código fala com qualquer provedor compatível com a API da OpenAI ([ADR 0004](docs/adr/0004-llm-e-embeddings.md)). |
| Embeddings | `bge-m3`, aberto e multilíngue (Ollama local, Cloudflare Workers AI na demo) | Mesmo modelo nos dois ambientes, pelo mesmo tipo de cliente; rodar dentro da API não cabe na hospedagem gratuita ([ADR 0004](docs/adr/0004-llm-e-embeddings.md)). |
| Busca | PostgreSQL + `pgvector` (índice HNSW) | Dados e vetores no mesmo banco, com filtro por bot em SQL ([ADR 0005](docs/adr/0005-pgvector-no-neon.md)). |
| Widget | Web Component em TypeScript strict, Vite em modo biblioteca | Um único `widget.js` de ~10 kB, sem dependências, que funciona em qualquer site; o Shadow DOM isola o CSS ([ADR 0001](docs/adr/0001-api-e-widget-embutivel.md)). |
| Testes | pytest + pytest-django; Vitest + Testing Library + MSW | Embeddings e LLM falsos no backend e API simulada no widget: nenhum teste depende de modelo ou de rede. |
| Qualidade | Ruff, ESLint (com tipos) + Prettier, GitHub Actions | Lint, formatação, checks e testes em todo PR, separados por backend (com PostgreSQL + pgvector) e widget. |

## Arquitetura

```mermaid
flowchart LR
    visitante([Visitante]) --> widget
    subgraph site [Site hospedeiro]
        widget[Widget JS]
    end
    widget -- pergunta --> api[API Django]
    api -- resposta em streaming --> widget
    operador([Operador]) -- load_bot --> api
    api -- textos --> emb[Embeddings: bge-m3]
    api -- trechos e vetores --> db[(PostgreSQL + pgvector)]
    api -- pergunta + trechos --> llm[LLM aberto]
```

O site carrega o widget com uma tag `<script>`, e o widget conversa com a API. O `load_bot` lê o pacote de um bot, divide cada documento em trechos por seção ([ADR 0008](docs/adr/0008-divisao-em-trechos.md)) e grava os trechos com seus vetores no PostgreSQL. Na conversa, a API transforma a pergunta em vetor e busca os trechos mais próximos **daquele bot**: uma única função faz toda busca e exige o bot, para um site nunca ver os documentos de outro ([ADR 0002](docs/adr/0002-varios-bots-por-instancia.md)). Se nenhum trecho estiver perto o bastante, a API recusa sem chamar o modelo; senão, manda só esses trechos ao LLM e repassa a resposta enquanto ela é escrita ([ADR 0009](docs/adr/0009-api-de-conversa.md)).

## Como rodar localmente

Pré-requisitos: Python 3.12, Node 24, Docker e [Ollama](https://ollama.com).

```bash
docker compose up -d
```

```bash
ollama pull bge-m3
```

```bash
ollama pull gemma3:4b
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
python manage.py run_eval ../demo/bots/livraria ../demo/bots/clinica --output ../docs/eval/minha-rodada.md
```

O `run_eval` usa o modelo configurado e leva alguns minutos no modelo local (cerca de 30 s por pergunta que chega ao LLM).

Para conversar pela API, suba o servidor ASGI (o `runserver` não envia o streaming aos poucos) e, em outro terminal, faça uma pergunta:

```bash
uvicorn assistente_rag.asgi:application --port 8000
```

```bash
curl -N -X POST localhost:8000/api/bots/livraria/chat -H 'Content-Type: application/json' -d '{"question": "Ganhei um livro de presente, posso trocar?"}'
```

Para ver os sites de demonstração com o widget, com a API rodando, em outro terminal:

```bash
cd widget
npm install
npm run dev
```

Abra http://localhost:5173/demo/ e escolha a livraria ou a clínica. Os `bot.json` de demonstração já permitem a origem `http://localhost:5173`. `npm run build` gera o `widget/dist/widget.js`, o arquivo que os sites carregam.

## Testes

```bash
cd backend
pytest
ruff check . && ruff format --check .
```

```bash
cd widget
npm run format:check && npm run lint && npm test && npm run build
```

Os testes do backend precisam do PostgreSQL do `docker compose` e cobrem:
- **leitura de documentos:** títulos e seções do Markdown, páginas e título do PDF, PDFs sem texto ou corrompidos;
- **divisão em trechos:** seções curtas inteiras, seções longas por parágrafo com sobreposição;
- **ingestão:** criação, reindexação só do que mudou, remoção, troca de modelo de embeddings e pacotes inválidos;
- **busca:** ordenação por similaridade, isolamento entre bots e recusa de vetores de outro modelo;
- **clientes de embeddings e LLM:** lotes, ordem, dimensões e erros do provedor, com APIs simuladas;
- **conversa:** validação da pergunta e do histórico, ordem dos eventos SSE, recusa sem chamar o modelo, documentos tratados como dados no prompt, falha do modelo, CORS por bot, limites por minuto e por dia, e IP atrás de proxy;
- **avaliação:** leitura e validação do `eval.toml`, cada verificação das respostas (fatos, citação, recusa indevida, premissa errada, manipulação), o relatório e o `run_eval` de ponta a ponta;
- **comandos** `load_bot`, `search` e `llm_check`.

Os testes do widget simulam a API com o MSW (uma requisição sem simulação falha o teste) e cobrem:
- **leitura do stream:** eventos divididos entre pedaços da rede, erros da API e conexão interrompida;
- **comportamento do visitante:** abrir e fechar (inclusive com Esc), perguntar, ver a resposta e as fontes, pergunta de seguimento com o histórico, recusa, limite de uso, validação da pergunta, avisos de "Pensando…" e "Acordando o servidor…", e resposta mostrada como texto, nunca como HTML;
- **montagem:** configuração pelos atributos `data-*` da tag `<script>`.

O CI roda em PRs e pushes na `main`, separado por pasta: o do backend quando muda o `backend/`, o do widget quando muda o `widget/`.

## Decisões e aprendizados

- **Qualidade medida, não suposta:** 32 perguntas de teste, verificadas sem um modelo dando nota, levaram o modelo local de 29 para 31 acertos: o prompt passou a corrigir perguntas com premissa errada, a distância máxima foi calibrada com as distâncias medidas e a temperatura baixa tornou as rodadas reproduzíveis ([ADR 0007](docs/adr/0007-avaliacao-das-respostas.md)).
- **Medir antes de decidir:** a ideia era gerar os embeddings dentro da API, mas a medição mostrou que nenhum modelo multilíngue cabe nos 512 MB da hospedagem gratuita (o menor ocupou 531 MB só carregado). O vocabulário multilíngue é o que pesa. O mesmo modelo aberto passou a ser servido por um provedor ([ADR 0004](docs/adr/0004-llm-e-embeddings.md)).
- **Trechos por seção, com contexto:** FAQs já vêm divididos por assunto, e o título da seção entra no vetor, porque uma resposta curta sozinha não diz do que trata ([ADR 0008](docs/adr/0008-divisao-em-trechos.md)).
- **Streaming de verdade exige código assíncrono:** sob ASGI, o Django lê um iterador síncrono inteiro antes de enviar; por isso a conversa usa uma view assíncrona com `AsyncOpenAI`, e o `runserver` (WSGI) não serve para testá-la ([ADR 0009](docs/adr/0009-api-de-conversa.md)).
- **Testar dentro do Shadow DOM:** o jsdom guarda o estilo calculado antigo depois de mudanças dentro do Shadow DOM, e o `user-event` envia as teclas para o elemento hospedeiro. Os testes consultam por texto e rótulo, conferem o atributo `hidden` e digitam com `fireEvent` direto na caixa de texto; a validação final foi no navegador.
- **Recusar antes de chamar o modelo:** se nenhum trecho estiver perto o bastante da pergunta, a resposta "não encontrei" sai na hora; o modelo não tem chance de inventar e a cota gratuita não é gasta ([ADR 0009](docs/adr/0009-api-de-conversa.md)).
- **Capacidade calculada pelo consumo medido:** o limite do plano gratuito do Groq é de tokens por dia, não de perguntas. Medindo o prompt real, cada resposta gasta cerca de 700 tokens; daí saem o teto diário da demonstração e a escolha do `gpt-oss-20b`, que empatou em qualidade com o melhor candidato mas é modelo de produção, não de prévia ([ADR 0004](docs/adr/0004-llm-e-embeddings.md)).

Todas as decisões estão em [docs/adr](docs/adr/).

## Próximos passos

O vídeo de demonstração, a ingestão de documentos pela API e o acoplamento a um app real estão no [ROADMAP](ROADMAP.md).

## Licença

[MIT](LICENSE).

## Autor

**Pablo Costa**

[![LinkedIn](https://img.shields.io/badge/LinkedIn-pablosilva013-0A66C2)](https://www.linkedin.com/in/pablosilva013)
[![GitHub](https://img.shields.io/badge/GitHub-pablosscosta-181717?logo=github&logoColor=white)](https://github.com/pablosscosta)
[![Portfólio](https://img.shields.io/badge/Portf%C3%B3lio-acessar-0F766E?logo=netlify&logoColor=white)](https://portfolio-pablosscosta.netlify.app/)
