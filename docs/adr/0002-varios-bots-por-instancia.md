# 0002. Vários bots numa mesma instância

- **Status:** aceita
- **Data:** 2026-12-01

## Contexto

A demonstração precisa mostrar o assistente em sites de domínios diferentes, e depois acoplá-lo a apps reais. Na hospedagem gratuita, cada serviço a mais consome horas e manutenção.

## Decisão

Uma instância atende **vários bots**. Cada `Bot` tem:

- identificador público (usado no `data-bot` do widget);
- origens permitidas (CORS);
- documentos, trechos e limites de uso próprios.

Toda consulta de documentos e trechos filtra pelo bot.

## Alternativas

- **Uma instância por site:** mais simples e coerente com o guia-promocoes (uma instância por região), mas cada site novo exigiria outro deploy e outro banco.
- **Um índice vetorial separado por bot:** isola mais, porém multiplica a infraestrutura sem necessidade nesta escala.

## Consequências

- Um deploy atende a demonstração e os apps acoplados depois.
- Esquecer o filtro por bot vazaria documentos de um site para outro; por isso, a busca passa por uma única função que exige o bot, e há testes de isolamento.
