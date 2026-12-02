import { http, HttpResponse } from "msw";
import { describe, expect, it, vi } from "vitest";

import { ChatError, fetchBotInfo, streamChat, type ChatHandlers } from "./api";
import { messages } from "./messages";
import { API_URL, answerEvents, botInfoUrl, chatUrl, server, sseResponse } from "./test/server";

function handlers(): ChatHandlers & { text: () => string } {
  const onToken = vi.fn<(text: string) => void>();
  return {
    onSources: vi.fn(),
    onToken,
    text: () => onToken.mock.calls.map(([piece]) => piece).join(""),
  };
}

const request = {
  apiUrl: API_URL,
  bot: "livraria",
  question: "Posso trocar?",
  history: [
    { role: "user" as const, content: "Oi" },
    { role: "assistant" as const, content: "Olá!" },
  ],
};

describe("streamChat", () => {
  it("sends the question with the history and streams sources then text", async () => {
    let body: unknown;
    server.use(
      http.post(chatUrl("livraria"), async ({ request }) => {
        body = await request.json();
        return sseResponse(answerEvents);
      }),
    );
    const received = handlers();

    await streamChat(request, received);

    expect(body).toEqual({ question: "Posso trocar?", history: request.history });
    expect(received.onSources).toHaveBeenCalledWith([
      { number: 1, label: "Trocas > Prazo", source_path: "docs/trocas.md" },
    ]);
    expect(received.text()).toBe("Sim, em até 30 dias [1].");
  });

  it("shows the API's own message when the request is refused", async () => {
    server.use(
      http.post(chatUrl("livraria"), () =>
        HttpResponse.json({ error: "Muitas perguntas em pouco tempo." }, { status: 429 }),
      ),
    );

    await expect(streamChat(request, handlers())).rejects.toThrow(
      new ChatError("Muitas perguntas em pouco tempo."),
    );
  });

  it("falls back to a generic message when the error has no readable body", async () => {
    server.use(
      http.post(chatUrl("livraria"), () => new HttpResponse("Bad gateway", { status: 502 })),
    );

    await expect(streamChat(request, handlers())).rejects.toThrow(messages.unexpectedError);
  });

  it("turns an error event into a ChatError with its message", async () => {
    server.use(
      http.post(chatUrl("livraria"), () =>
        sseResponse([
          ["sources", { sources: [] }],
          ["error", { message: "Não consegui gerar a resposta agora." }],
        ]),
      ),
    );

    await expect(streamChat(request, handlers())).rejects.toThrow(
      "Não consegui gerar a resposta agora.",
    );
  });

  it("reports a dropped connection when the stream ends before done", async () => {
    server.use(http.post(chatUrl("livraria"), () => sseResponse(answerEvents.slice(0, 2))));

    await expect(streamChat(request, handlers())).rejects.toThrow(messages.networkError);
  });

  it("reports a network failure in words the visitor understands", async () => {
    server.use(http.post(chatUrl("livraria"), () => HttpResponse.error()));

    await expect(streamChat(request, handlers())).rejects.toThrow(messages.networkError);
  });
});

describe("fetchBotInfo", () => {
  it("returns the bot's name and suggested questions", async () => {
    server.use(
      http.get(botInfoUrl("clinica"), () =>
        HttpResponse.json({ name: "Clínica", suggested_questions: ["Vocês vacinam gatos?"] }),
      ),
    );

    await expect(fetchBotInfo(API_URL, "clinica")).resolves.toEqual({
      name: "Clínica",
      suggested_questions: ["Vocês vacinam gatos?"],
    });
  });

  it("reports the API's message when the bot is not available", async () => {
    server.use(
      http.get(botInfoUrl("clinica"), () =>
        HttpResponse.json({ error: "Assistente não encontrado." }, { status: 404 }),
      ),
    );

    await expect(fetchBotInfo(API_URL, "clinica")).rejects.toThrow("Assistente não encontrado.");
  });
});
