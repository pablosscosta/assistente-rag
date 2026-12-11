# 0004. Modelos abertos para respostas e embeddings

- **Status:** aceita
- **Data:** 2026-12-01

## Contexto

A demonstração é pública: qualquer pessoa pode fazer perguntas. Os requisitos:

1. **Custo zero e sem cartão**: no limite, a demo para, mas nada é cobrado.
2. **Modelos de pesos abertos**, sem depender de um único fornecedor.
3. **Bom em português**: o modelo precisa seguir a instrução de usar só os trechos fornecidos, citar as fontes e recusar o que estiver fora do assunto.
4. **Cabe na hospedagem gratuita**: o servidor do Render tem 512 MB de RAM ([ADR 0006](0006-hospedagem-render-neon.md)), pouco para rodar um LLM.

Opções conferidas em 2026-12-01 (limites de planos gratuitos mudam; os números do Groq vêm de fontes de terceiros e serão conferidos no painel da conta):

| Onde o modelo roda | Limite gratuito | Ao passar do limite |
|---|---|---|
| Ollama, na máquina do desenvolvedor | sem limite (usa a máquina local) | — |
| Groq (gpt-oss-120b, Llama 3.3 70B) | cerca de 1.000 requisições/dia e 30/minuto (conferido em 2026-12-11: ver a decisão) | erro 429, sem cobrança |
| OpenRouter, modelos `:free` | 50 requisições/dia sem créditos comprados | erro 429 |
| Cloudflare Workers AI | 10 mil "neurons"/dia | erro |

## Decisão

- **Respostas: LLM de pesos abertos por uma API compatível com a da OpenAI.** O mesmo cliente fala com qualquer provedor que siga esse formato; muda só a configuração (`LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY`):
  - **desenvolvimento:** Ollama, na máquina local;
  - **demonstração:** Groq, no plano gratuito.
  O modelo da demonstração é escolhido pela avaliação ([ADR 0007](0007-avaliacao-das-respostas.md)), comparando candidatos como gpt-oss, Llama, Qwen e Gemma.
- **Modelo da demonstração: `openai/gpt-oss-20b` no Groq** (revisão de 2026-12-11). Limites do plano gratuito conferidos no painel da conta: por modelo, 30 requisições/minuto, 1.000/dia, 8 mil tokens/minuto e **200 mil tokens/dia**; o limite que pesa é o de tokens por dia. Consumo medido com o prompt real, em 10 perguntas, e avaliação completa de 32 perguntas:

  | Modelo | Tokens por resposta (sem histórico) | Respostas/dia | Avaliação | Situação no Groq |
  |---|---|---|---|---|
  | `gpt-oss-120b` | 664 | ~300 | — (citou `【4】` em vez de `[4]`) | produção |
  | `gpt-oss-20b` | 692 | ~290 | [31/32](../eval/2026-12-11-groq-gpt-oss-20b.md) (a falha era a verificação: aceitava "8h", não "8 h") | **produção** |
  | `qwen3.8-27b` | 562 | ~356 | [32/32](../eval/2026-12-11-groq-qwen3.8-27b.md) | prévia |

  A qualidade empatou; decidiu a estabilidade: o Groq avisa que modelos de prévia podem ser descontinuados com pouco aviso, o que derrubaria a demonstração em silêncio. O `gpt-oss-20b` também é o mais barato se a demonstração um dia usar um plano pago. As respostas levam cerca de 1 s (20 a 50 s no modelo local).
- **Modelo local: `gemma3:4b`.** Em 2026-12-02, três modelos foram comparados numa máquina sem GPU, com as mesmas três perguntas, o prompt e as fontes reais da API ([`scripts/compare_llms.py`](../../scripts/compare_llms.py)):

  | Modelo | Tempo total por resposta | Acertos |
  |---|---|---|
  | `qwen3:4b` | 70 a 137 s | 3/3 |
  | `qwen2.5:3b` | 16 a 27 s | 2/3: deu o preço da castração de macho para uma gata |
  | `gemma3:4b` | 25 a 30 s | 3/3, com citações |

  O `qwen3` raciocina antes de responder (centenas de tokens que o visitante não vê), e desligar isso pelo `reasoning_effort` só fez o raciocínio aparecer no texto, em inglês. O `qwen2.5` é o mais rápido, mas inventar um preço é o erro que o prompt mais proíbe.
- **Embeddings: o modelo aberto e multilíngue `bge-m3` (1024 dimensões) por uma API compatível com a da OpenAI**, como o LLM: Ollama em desenvolvimento e Cloudflare Workers AI na demonstração (plano gratuito: 10 mil "neurons"/dia; o `bge-m3` gasta 1.075 por milhão de tokens, cerca de 9 milhões de tokens/dia). Cada ambiente indexa os documentos com o próprio provedor, e o modelo usado fica gravado em cada documento.
- **Por que não rodar os embeddings dentro da API:** a primeira tarefa do MVP mediu modelos multilíngues com `fastembed` (ONNX, uma thread), com o script [`scripts/measure_embeddings.py`](../../scripts/measure_embeddings.py), em 2026-12-01. Nenhum cabe nos 512 MB do Render, porque o vocabulário multilíngue (cerca de 250 mil tokens) pesa mesmo nos modelos pequenos:

  | Modelo | Memória com o modelo carregado | Acerto no 1º resultado (12 perguntas em pt-BR) |
  |---|---|---|
  | `paraphrase-multilingual-MiniLM-L12-v2` | 661 MB | 9/12 |
  | `multilingual-e5-small` | 829 MB | 10/12 |
  | `multilingual-e5-small` quantizado (int8) | 531 MB | não medido |
  | `potion-multilingual-128M` | 1.295 MB (pico) | 7/12 |
- **Interfaces no código** (`Protocol`) para o LLM e para os embeddings; os testes usam implementações falsas e nunca chamam provedor externo.
- **Uso sob controle:** teto diário global abaixo do limite do provedor, limite por IP, tamanho máximo da pergunta e cache de perguntas idênticas. Atingido o teto, o widget avisa que a demo volta no dia seguinte.

## Alternativas

- **Claude (Anthropic):** respostas melhores e custo baixo por pergunta, mas a API não tem plano gratuito (créditos pré-pagos, mínimo de US$ 5) e o modelo é fechado.
- **Gemini no plano gratuito:** custo zero, mas o modelo é fechado, os dados do plano gratuito podem ser usados pelo provedor e os limites mudam com frequência.
- **Rodar o LLM no próprio servidor:** não cabe nos 512 MB do plano gratuito; exigiria uma máquina paga.
- **Embeddings por API paga (Voyage, OpenAI):** boa qualidade, mas modelos fechados e pagos.
- **Embeddings dentro da API (`fastembed`):** sem chamada externa, mas não cabem nos 512 MB (medição acima).
- **Hospedagem paga com mais memória:** resolveria os embeddings locais, mas quebra o requisito de custo zero.

## Consequências

- A demonstração não tem custo nem exige cartão em nenhum serviço.
- Trocar de provedor é configuração, não código. Trocar o modelo de embeddings exige reindexar os documentos, porque vetores de modelos diferentes não são comparáveis.
- Modelos abertos menores erram mais ao citar e ao recusar; a avaliação mede isso antes de cada troca de modelo.
- Num dia de muito acesso, a demo pode ficar indisponível até o dia seguinte.
- Cada pergunta faz duas chamadas externas na demonstração (embeddings e LLM); as duas usam o mesmo cliente (`openai`), com URL, modelo e chave configuráveis.
- O Ollama e o Cloudflare servem o mesmo modelo, mas com execuções diferentes: os vetores não são idênticos, por isso um banco nunca mistura documentos indexados por provedores diferentes.
