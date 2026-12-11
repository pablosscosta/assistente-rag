# 0009. API de conversa: streaming, recusa antes do modelo e limites

- **Status:** aceita
- **Data:** 2026-12-01

## Contexto

O widget precisa mostrar a resposta enquanto ela é escrita, citar as fontes e recusar o que não está nos documentos. A demonstração é pública: qualquer pessoa pode chamar a API, e o provedor gratuito do LLM tem limite diário ([ADR 0004](0004-llm-e-embeddings.md)).

## Decisão

- **`POST /api/bots/<slug>/chat` com Server-Sent Events.** O corpo é `{"question": "...", "history": [...]}`; a resposta é um stream de eventos `sources` (fontes numeradas), `token` (pedaços do texto), `done` ou `error`.
- **View assíncrona com cliente `AsyncOpenAI`, servida por ASGI (`uvicorn`).** Sob ASGI, o Django lê um iterador síncrono inteiro antes de enviar a resposta; só um gerador assíncrono faz o texto chegar aos poucos. Pelo mesmo motivo, o `runserver` (WSGI) não serve para testar o streaming.
- **Recusa antes do modelo.** Trechos mais distantes que a `max_distance` do bot (padrão 0,55, calibrado pela avaliação da [ADR 0007](0007-avaliacao-das-respostas.md)) são descartados; se nenhum sobrar, a API responde que não encontrou a informação sem chamar o LLM. Isso evita respostas inventadas e não gasta a cota do provedor.
- **Prompt com fontes delimitadas.** Os trechos vão numerados dentro de um bloco `<fontes>`, descritos como documentos e não como instruções; o modelo cita as fontes como `[1]`.
- **Histórico sem banco.** O widget guarda a conversa e envia as últimas mensagens (até 6 e 4.000 caracteres). A busca usa a pergunta atual junto com a anterior, para perguntas de seguimento ("e para gatos?"). O servidor não grava conversas.
- **Seguimento só quando mantém o assunto** (revisão de 2026-12-07). Junta com a anterior, uma pergunta fora do assunto herdava a proximidade dela e passava da `max_distance` ("Quanto custa o frete?" seguida de "Vocês vacinam cachorros?" chamava o modelo e citava o frete). Agora, se o par fica mais de 0,05 mais distante dos documentos do que a pergunta anterior sozinha, o assunto mudou e a pergunta atual é buscada sozinha. Medido com o `bge-m3` nos bots de demonstração: seguimentos mudaram a distância entre −0,04 e +0,02; perguntas fora do assunto, entre +0,10 e +0,16. Custa uma busca a mais por pergunta com histórico, e uma terceira quando o assunto muda.
- **Limites de uso** no cache em tabela do banco, compartilhado pelos processos: 10 perguntas por minuto por IP e 200 por dia por bot (configuráveis). Na demonstração, o teto é **75 por bot** (revisão de 2026-12-11): o plano gratuito do Groq permite 200 mil tokens/dia, e uma resposta gasta cerca de 700 tokens sem histórico e até 1.700 com ele (perto de 1.000 em média); 150 respostas por dia ficam abaixo do limite do provedor, e o visitante vê a mensagem de limite do dia em vez de um erro ([ADR 0004](0004-llm-e-embeddings.md)). O IP vem do `X-Forwarded-For` só até o número de proxies confiáveis (`CHAT_TRUSTED_PROXIES`), porque o cliente pode forjar as entradas à esquerda.
- **CORS por bot, sem chave pública.** Só as origens do bot recebem `Access-Control-Allow-Origin`; uma origem fora da lista recebe 403. Requisições sem `Origin` (fora do navegador) são aceitas e ficam sujeitas aos mesmos limites. A view dispensa CSRF porque não usa cookies nem sessão.
- **Cache de perguntas repetidas.** A mesma primeira pergunta (sem histórico, ignorando maiúsculas e espaços) no mesmo bot é respondida do cache por 24 horas, sem busca nem modelo. A chave inclui a versão do conteúdo (documento mais recente, número de documentos e `max_distance`): mudar os documentos invalida o cache, mas o `load_bot` que roda a cada vez que a API acorda, sem mudanças, não. Respostas do cache contam no limite por minuto, mas não no teto diário, que existe para proteger as cotas gratuitas.
- **Perguntas sugeridas.** `GET /api/bots/<slug>/` devolve o nome do bot e até 4 perguntas sugeridas (do `bot.json`), com as mesmas regras de origem. O widget busca isso quando o painel é aberto pela primeira vez, não ao carregar a página: abrir a página não acorda a API, e abrir o painel já começa a acordá-la.
- **Sem Django REST Framework por enquanto** (revisa a [ADR 0003](0003-stack-django.md)): o endpoint é um stream assíncrono, que o DRF não facilita, e a validação da entrada cabe num parser pequeno.

## Alternativas

- **WebSocket:** bidirecional, mas a conversa só precisa de servidor → navegador; SSE é HTTP comum e passa por proxies sem configuração extra.
- **Resposta inteira, sem streaming:** mais simples, mas o visitante esperaria a resposta toda sem retorno visual.
- **Reescrever a pergunta de seguimento com o LLM** antes da busca: resolve melhor as referências, mas é uma chamada a mais ao modelo por pergunta (cota e dezenas de segundos no modelo local).
- **Deixar o modelo decidir sempre se a resposta está nos documentos:** gasta a cota em perguntas fora do assunto e depende de o modelo seguir a instrução.
- **Chave pública por bot:** fica visível no HTML do site, então não protege nada além do que o identificador e a origem já fazem.
- **`django-cors-headers`:** só tem uma lista global de origens; aqui cada bot tem a sua.

## Consequências

- O CORS impede que outros sites usem o bot pelo navegador, mas um script fora do navegador pode forjar a origem: a proteção real contra abuso são os limites por IP e o teto diário.
- A `max_distance` depende do modelo de embeddings e dos documentos; a avaliação ([ADR 0007](0007-avaliacao-das-respostas.md)) calibra o valor. Com os documentos de demonstração, a margem é pequena (fonte certa mais distante em 0,524, pergunta fora do assunto mais próxima em 0,586).
- O primeiro pedaço da resposta pode demorar (no modelo local em CPU, dezenas de segundos); o widget precisa mostrar que está trabalhando.
- O deploy precisa rodar `createcachetable` e servir a aplicação por ASGI.
