# 0008. Divisão dos documentos em trechos por seção

- **Status:** aceita
- **Data:** 2026-12-01

## Contexto

A busca devolve trechos, não documentos inteiros: cada trecho vira um vetor e pode ser citado na resposta. Trechos grandes demais misturam assuntos e diluem o vetor; pequenos demais cortam uma resposta no meio. Os documentos de um site costumam ser perguntas frequentes e regras, já organizados por assunto.

## Decisão

- **A seção é a unidade.** No Markdown, cada título abre uma seção; o primeiro título de nível 1 é o título do documento, e os demais formam o caminho da seção (ex.: "Prazo > Presentes"). No PDF, cada página é uma seção ("Página 3"), porque a estrutura de títulos se perde na conversão.
- **Só seções longas são divididas**: acima de 1.500 caracteres, a divisão é por parágrafos, repetindo o último parágrafo de um trecho no início do seguinte. Um parágrafo sozinho acima do limite é cortado entre palavras.
- **O vetor é gerado com contexto**: título do documento e caminho da seção vêm antes do texto ("Trocas e devoluções > Prazo para troca"), porque respostas curtas sozinhas ("Trinta dias.") não dizem do que tratam.
- **Reindexação só do que mudou**: cada documento guarda o hash do arquivo e o modelo de embeddings; o `load_bot` pula o que não mudou.

## Alternativas

- **Janelas de tamanho fixo (ex.: 500 tokens com sobreposição):** simples e independentes do formato, mas cortam respostas no meio e misturam seções vizinhas.
- **Divisão semântica (por mudança de assunto calculada com embeddings):** mais cara e difícil de explicar para documentos que já vêm divididos por assunto.

## Consequências

- O operador melhora a busca escrevendo bons títulos, algo que ele entende sem saber de embeddings.
- PDFs sem estrutura viram trechos por página; um PDF longo e corrido rende trechos piores que um Markdown bem dividido.
- O limite de 1.500 caracteres é um ponto de partida; a avaliação ([ADR 0007](0007-avaliacao-das-respostas.md)) é que vai dizer se ele deve mudar.
