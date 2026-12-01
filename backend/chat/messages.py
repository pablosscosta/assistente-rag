"""Texts the API sends to visitors (pt-BR), kept in one place."""

NOT_FOUND = (
    "Não encontrei essa informação nos documentos de {bot_name}. "
    "Tente perguntar de outro jeito ou fale com o atendimento."
)
EMPTY_QUESTION = "Escreva uma pergunta."
QUESTION_TOO_LONG = "A pergunta pode ter no máximo {max_chars} caracteres."
INVALID_REQUEST = "Requisição inválida: {detail}"
BOT_NOT_FOUND = "Assistente não encontrado."
ORIGIN_NOT_ALLOWED = "Este site não pode usar este assistente."
RATE_LIMITED = "Muitas perguntas em pouco tempo. Espere um minuto e tente de novo."
DAILY_LIMIT = "O assistente atingiu o limite de perguntas de hoje. Volte amanhã."
ANSWER_FAILED = "Não consegui gerar a resposta agora. Tente de novo em instantes."
