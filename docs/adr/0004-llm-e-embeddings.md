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
| Groq (gpt-oss-120b, Llama 3.3 70B) | cerca de 1.000 requisições/dia e 30/minuto | erro 429, sem cobrança |
| OpenRouter, modelos `:free` | 50 requisições/dia sem créditos comprados | erro 429 |
| Cloudflare Workers AI | 10 mil "neurons"/dia | erro |

## Decisão

- **Respostas: LLM de pesos abertos por uma API compatível com a da OpenAI.** O mesmo cliente fala com qualquer provedor que siga esse formato; muda só a configuração (`LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY`):
  - **desenvolvimento:** Ollama, na máquina local;
  - **demonstração:** Groq, no plano gratuito.
  O modelo é escolhido pela avaliação ([ADR 0007](0007-avaliacao-das-respostas.md)), comparando candidatos como gpt-oss, Llama, Qwen e Gemma.
- **Embeddings: modelo aberto e multilíngue rodando dentro da própria API**, com `fastembed` (ONNX, sem GPU). Candidato inicial: `multilingual-e5-small`. A primeira tarefa do MVP mede se ele cabe nos 512 MB junto com o Django; se não couber, o mesmo tipo de modelo é usado por um provedor (Cloudflare Workers AI ou Hugging Face).
- **Interfaces no código** (`Protocol`) para o LLM e para os embeddings; os testes usam implementações falsas e nunca chamam provedor externo.
- **Uso sob controle:** teto diário global abaixo do limite do provedor, limite por IP, tamanho máximo da pergunta e cache de perguntas idênticas. Atingido o teto, o widget avisa que a demo volta no dia seguinte.

## Alternativas

- **Claude (Anthropic):** respostas melhores e custo baixo por pergunta, mas a API não tem plano gratuito (créditos pré-pagos, mínimo de US$ 5) e o modelo é fechado.
- **Gemini no plano gratuito:** custo zero, mas o modelo é fechado, os dados do plano gratuito podem ser usados pelo provedor e os limites mudam com frequência.
- **Rodar o LLM no próprio servidor:** não cabe nos 512 MB do plano gratuito; exigiria uma máquina paga.
- **Embeddings por API paga (Voyage, OpenAI):** boa qualidade, mas cria um segundo fornecedor e uma chave a mais para algo que um modelo pequeno resolve.

## Consequências

- A demonstração não tem custo nem exige cartão em nenhum serviço.
- Trocar de provedor é configuração, não código. Trocar o modelo de embeddings exige reindexar os documentos, porque vetores de modelos diferentes não são comparáveis.
- Modelos abertos menores erram mais ao citar e ao recusar; a avaliação mede isso antes de cada troca de modelo.
- Num dia de muito acesso, a demo pode ficar indisponível até o dia seguinte.
- Os embeddings locais aumentam o tempo de início do servidor (carregar o modelo), somado ao tempo de acordar do Render.
