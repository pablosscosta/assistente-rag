# 0001. API própria e widget embutível

- **Status:** aceita
- **Data:** 2026-12-01

## Contexto

O assistente precisa funcionar em qualquer site, não só num app específico. Os sites que vão recebê-lo podem ser feitos em React, Rails, Django ou HTML puro. Além disso, o conteúdo de um site tem dois tipos: o que muda pouco (perguntas frequentes, regras, "como funciona") e o que muda todo dia (promoções, estoque, horários).

## Decisão

- **API própria** (Django) com o endpoint de conversa, respondendo em streaming.
- **Widget como Web Component** em TypeScript, com Shadow DOM, empacotado pelo Vite em modo biblioteca e servido pela própria API. O site embute com uma tag:

  ```html
  <script src="https://<api>/widget.js" data-bot="<bot>" defer></script>
  ```

- **O que muda pouco entra como documento** e é indexado (RAG): pelo comando `ingest` e pelo admin no MVP; por uma API de ingestão com chave secreta depois.
- **O que muda todo dia não é indexado.** Numa fase seguinte, o bot ganha ferramentas só de leitura (requisições GET a domínios permitidos) que o modelo chama na hora da pergunta. MCP é uma evolução possível e terá ADR própria.

## Alternativas

- **Widget em React:** colocaria um React dentro do site de outra pessoa, com risco de versões conflitantes e um pacote maior.
- **iframe:** isola bem, mas dificulta ajustar o tamanho e o visual ao site e passar contexto da página.
- **Indexar tudo, inclusive dados ao vivo:** respostas com promoções vencidas e reindexação constante.

## Consequências

- Qualquer site adota o assistente sem mudar a própria stack.
- O widget não usa framework: componentes e estado ficam simples de propósito.
- A API precisa de CORS por bot (só as origens cadastradas podem conversar).
