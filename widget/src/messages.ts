/** Every text the widget shows (pt-BR), kept in one place. */
export const messages = {
  defaultTitle: "Assistente virtual",
  open: "Abrir o assistente",
  close: "Fechar o assistente",
  greeting: "Olá! Pergunte o que quiser sobre este site.",
  placeholder: "Escreva sua pergunta…",
  send: "Enviar",
  sources: "Fontes",
  suggestions: "Perguntas sugeridas",
  suggestionsUnavailable: "Não foi possível carregar as perguntas sugeridas.",
  thinking: "Pensando…",
  wakingUp: "Acordando o servidor… a primeira pergunta pode levar até um minuto.",
  emptyQuestion: "Escreva uma pergunta.",
  questionTooLong: (maxChars: number) => `A pergunta pode ter no máximo ${maxChars} caracteres.`,
  networkError: "Não consegui falar com o assistente. Verifique sua conexão e tente de novo.",
  unexpectedError: "Algo deu errado. Tente de novo em instantes.",
  missingBot: 'O widget do assistente precisa do atributo data-bot, por exemplo data-bot="loja".',
} as const;
