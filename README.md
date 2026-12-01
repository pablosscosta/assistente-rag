# Assistente RAG

Chatbot de IA open source que qualquer site embute com uma tag `<script>`: ele responde perguntas com base nos documentos daquele site, cita as fontes e recusa o que estiver fora do assunto.

[![Licença: MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-blue.svg)](LICENSE)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-6-092E20?logo=django&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-pgvector-4169E1?logo=postgresql&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-strict-3178C6?logo=typescript&logoColor=white)

## Demonstração

O projeto está em fase de planejamento: ainda não há código nem deploy. As decisões já tomadas estão em [docs/adr](docs/adr/) e o escopo da primeira versão, no [ROADMAP](ROADMAP.md).

A demonstração vai usar **dados fictícios**, em sites de domínios diferentes, para mostrar que o mesmo assistente se adapta a qualquer site.

## Funcionalidades

Ainda nenhuma pronta. O que a primeira versão vai entregar está no [ROADMAP](ROADMAP.md).

## Tecnologias

| Camada | Tecnologia | Por quê |
|---|---|---|
| API | Django 6 + Django REST Framework (ASGI) | Admin pronto para gerenciar bots e documentos, ORM com suporte ao `pgvector` e respostas em streaming com views assíncronas ([ADR 0003](docs/adr/0003-stack-django.md)). |
| Respostas | LLM de pesos abertos (Ollama local, Groq na demo) | Sem custo e sem depender de um fornecedor: o mesmo código fala com qualquer provedor compatível com a API da OpenAI ([ADR 0004](docs/adr/0004-llm-e-embeddings.md)). |
| Embeddings | Modelo aberto multilíngue com `fastembed` | Roda dentro da própria API, sem GPU e sem chamada externa ([ADR 0004](docs/adr/0004-llm-e-embeddings.md)). |
| Busca | PostgreSQL + `pgvector` | Dados e vetores no mesmo banco, com filtro por bot em SQL ([ADR 0005](docs/adr/0005-pgvector-no-neon.md)). |
| Widget | Web Component em TypeScript + Vite | Funciona em qualquer site, sem conflito de estilos ([ADR 0001](docs/adr/0001-api-e-widget-embutivel.md)). |

## Arquitetura

```mermaid
flowchart LR
    visitante([Visitante]) --> widget
    subgraph site [Site hospedeiro]
        widget[Widget JS]
    end
    widget -- pergunta / resposta em streaming --> api[API Django]
    operador([Operador]) --> admin[Admin do Django]
    admin --> api
    api --> db[(PostgreSQL + pgvector)]
    api --> llm[LLM aberto: Ollama ou Groq]
```

O site hospedeiro carrega o widget, que conversa com a API. A API transforma a pergunta em embedding (com um modelo aberto que roda nela mesma), busca os trechos mais próximos **daquele bot** no PostgreSQL e manda só esses trechos ao modelo, que responde citando as fontes. Uma mesma instância atende vários bots, cada um com seus documentos e origens permitidas ([ADR 0002](docs/adr/0002-varios-bots-por-instancia.md)).

## Decisões e aprendizados

- **Widget como Web Component, não React:** precisa funcionar em qualquer site, e o Shadow DOM isola o CSS ([ADR 0001](docs/adr/0001-api-e-widget-embutivel.md)).
- **Documentos para o que muda pouco, ferramentas para dados ao vivo:** promoção ou estoque indexados ficam velhos; esses dados serão consultados na hora, pela API do site ([ADR 0001](docs/adr/0001-api-e-widget-embutivel.md)).
- **Qualidade medida, não suposta:** um conjunto de perguntas de teste mede a busca e as respostas ([ADR 0007](docs/adr/0007-avaliacao-das-respostas.md)).

Todas as decisões estão em [docs/adr](docs/adr/).

## Próximos passos

O MVP (ingestão, busca, conversa com citações, widget, avaliação e deploy) e as fases seguintes (dados ao vivo, MCP e acoplamento a um app real) estão no [ROADMAP](ROADMAP.md).

## Licença

[MIT](LICENSE).

## Autor

**Pablo Costa**

[![LinkedIn](https://img.shields.io/badge/LinkedIn-pablosilva013-0A66C2)](https://www.linkedin.com/in/pablosilva013)
[![GitHub](https://img.shields.io/badge/GitHub-pablosscosta-181717?logo=github&logoColor=white)](https://github.com/pablosscosta)
[![Portfólio](https://img.shields.io/badge/Portf%C3%B3lio-acessar-0F766E?logo=netlify&logoColor=white)](https://portfolio-pablosscosta.netlify.app/)
