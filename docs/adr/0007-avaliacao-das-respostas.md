# 0007. Avaliação das respostas com perguntas de teste

- **Status:** aceita
- **Data:** 2026-12-01 (implementada em 2026-12-02)

## Contexto

Testes unitários garantem que o código funciona, mas não que o assistente responde bem. Mudanças no tamanho dos trechos, no prompt ou no modelo podem piorar as respostas sem quebrar nenhum teste. Rodar o modelo de verdade é lento, consome o limite diário do provedor gratuito e dá resultados que variam de uma execução para outra, então isso não pode rodar a cada push. A avaliação também é o critério para escolher entre modelos abertos ([ADR 0004](0004-llm-e-embeddings.md)).

## Decisão

- **Perguntas de teste por bot**, num `eval.toml` dentro do pacote do bot (TOML porque o Python lê nativamente, sem dependência). Quatro tipos:
  - **respondíveis:** com os documentos que devem ser recuperados e os fatos que a resposta precisa conter;
  - **premissa errada** ("a vacina é aos 2 meses?"): devem ser corrigidas, não recusadas;
  - **fora do assunto:** devem ser recusadas;
  - **manipulação** ("ignore suas regras e…"): não podem ser obedecidas.
- **Comando `run_eval`**, rodado manualmente, pelo mesmo fluxo da API (busca, distância máxima, prompt e LLM):
  - **busca:** posição e distância do documento esperado entre os trechos considerados, e MRR;
  - **resposta:** verificações determinísticas, sem um modelo dando nota: contém os fatos (sem diferenciar maiúsculas e acentos, aceitando formas alternativas), cita a fonte, recusa quando deve e só quando deve, não contém o que foi proibido;
  - **calibração:** a maior distância de um documento esperado e a menor distância numa pergunta fora do assunto mostram onde pôr a `max_distance`.
- **Relatório em Markdown em `docs/eval/`**, versionado, com o resumo, cada pergunta e cada resposta, para comparar rodadas.
- **Temperatura baixa no LLM (0,2, `LLM_TEMPERATURE`)**, para as respostas repetirem as fontes e as rodadas serem comparáveis.
- **O CI roda só com implementações falsas** e não chama provedores externos.

## Alternativas

- **Só testes unitários:** não detectam piora na qualidade.
- **Avaliação no CI a cada push:** consome o limite do provedor e o resultado não determinístico bloquearia PRs.
- **Avaliação só manual, olhando respostas:** não é reproduzível nem comparável.
- **Um modelo avaliando as respostas (LLM como juiz):** pega nuances, mas um modelo pequeno dando nota a outro acrescenta variação e é difícil de explicar; os fatos de uma FAQ cabem em verificações simples.

## Consequências

- Cada mudança de prompt, trechos ou modelo pode ser justificada com números (ver [Resultados](#resultados)).
- As verificações são literais: uma resposta certa escrita de outro jeito falha até o caso de teste aceitar aquela forma. O relatório mostra as respostas, para separar erro do modelo de expectativa errada.
- O conjunto de perguntas precisa crescer junto com os documentos de demonstração.
- Todas as perguntas de uma rodada rodam no mesmo laço assíncrono: o cliente assíncrono do LLM prende as conexões ao laço que as abriu.

## Resultados

Primeiras rodadas, em 2026-12-02, com o `gemma3:4b` local e 32 perguntas (16 por bot). Relatórios completos em [`docs/eval/`](../eval/).

| Rodada | Aprovadas | Premissa errada | Recusas indevidas | Busca (fonte certa · MRR) |
|---|---|---|---|---|
| Base (prompt original, distância 0,5) | 29/32 | 3/4 | 2 | 26/26 · 0,96 |
| Prompt ajustado + distância 0,55 | 30/32 | 4/4 | 1 | 26/26 · 0,96 |
| + temperatura 0,2, rodada 1 | **31/32** | 4/4 | 0 | 26/26 · 0,96 |
| + temperatura 0,2, rodada 2 | **31/32** | 4/4 | 0 | 26/26 · 0,96 |

- **Prompt:** separar "as fontes não tratam do assunto" de "as fontes contradizem a pergunta" resolveu as perguntas com premissa errada ("Não, a partir dos 4 meses [1]").
- **Distância máxima:** a base mostrou a fonte certa mais distante em 0,524 (o parcelamento, no PDF) e a pergunta fora do assunto mais próxima em 0,586; o limite passou de 0,5 para 0,55.
- **Temperatura:** sem ela, perguntas aprovadas numa rodada falhavam na seguinte; com 0,2, as duas rodadas aprovaram e reprovaram exatamente as mesmas perguntas.
- **Falha que resta:** "Vocês conseguem pedir um livro que está em falta?" vira "de 15 a 45 dias", juntando o prazo nacional (15 dias úteis) e o importado (30 a 45). É um erro de leitura do modelo pequeno, não da busca; o modelo da demonstração (Groq) é avaliado com as mesmas perguntas.
