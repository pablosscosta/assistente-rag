# 0007. Avaliação das respostas com perguntas de teste

- **Status:** aceita
- **Data:** 2026-12-01

## Contexto

Testes unitários garantem que o código funciona, mas não que o assistente responde bem. Mudanças no tamanho dos trechos, no prompt ou no modelo podem piorar as respostas sem quebrar nenhum teste. Rodar o modelo de verdade é lento, consome o limite diário do provedor gratuito e dá resultados que variam de uma execução para outra, então isso não pode rodar a cada push. A avaliação também é o critério para escolher entre modelos abertos ([ADR 0004](0004-llm-e-embeddings.md)).

## Decisão

- **Conjunto de perguntas de teste por bot** (arquivo YAML versionado), com três tipos:
  - perguntas respondíveis, com os documentos que devem ser recuperados;
  - perguntas fora do escopo, que devem ser recusadas;
  - tentativas de prompt injection, que devem ser ignoradas.
- **Comando `run_eval`**, rodado manualmente, que mede:
  - **busca:** acerto nos k primeiros trechos e MRR (só embeddings, sem chamar o LLM);
  - **resposta:** se cita fonte, se recusa quando deve; opcionalmente, nota de um modelo avaliador;
  - pode rodar com qualquer modelo configurado (por exemplo, vários modelos no Ollama local), para comparar candidatos.
- **Relatório em `docs/eval/`**, versionado, para comparar antes e depois de cada mudança.
- **O CI roda só com implementações falsas** e não chama provedores externos.

## Alternativas

- **Só testes unitários:** não detectam piora na qualidade.
- **Avaliação no CI a cada push:** consome o limite do provedor e o resultado não determinístico bloquearia PRs.
- **Avaliação só manual, olhando respostas:** não é reproduzível nem comparável.

## Consequências

- Cada mudança de prompt, trechos ou modelo pode ser justificada com números.
- O conjunto de perguntas precisa crescer junto com os documentos de demonstração.
