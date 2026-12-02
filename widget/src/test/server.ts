import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";

export const API_URL = "https://api.exemplo.test";
export const chatUrl = (bot: string) => `${API_URL}/api/bots/${bot}/chat`;
export const botInfoUrl = (bot: string) => `${API_URL}/api/bots/${bot}/`;

/** Opening the widget asks for the bot's suggestions; by default there are none. */
export const server = setupServer(
  http.get(botInfoUrl(":bot"), () => HttpResponse.json({ name: "Bot", suggested_questions: [] })),
);

export type SseEvents = [name: string, data: unknown][];

/**
 * A Server-Sent Events response sent in small pieces, so events arrive split across chunks
 * as they do over a real network.
 */
export function sseResponse(events: SseEvents, chunkSize = 7): HttpResponse<ReadableStream> {
  const text = events
    .map(([name, data]) => `event: ${name}\ndata: ${JSON.stringify(data)}\n\n`)
    .join("");
  const bytes = new TextEncoder().encode(text);
  const stream = new ReadableStream<Uint8Array>({
    start(controller) {
      for (let start = 0; start < bytes.length; start += chunkSize) {
        controller.enqueue(bytes.slice(start, start + chunkSize));
      }
      controller.close();
    },
  });
  return new HttpResponse(stream, { headers: { "Content-Type": "text/event-stream" } });
}

export const answerEvents: SseEvents = [
  ["sources", { sources: [{ number: 1, label: "Trocas > Prazo", source_path: "docs/trocas.md" }] }],
  ["token", { text: "Sim, em até " }],
  ["token", { text: "30 dias [1]." }],
  ["done", { answered: true }],
];
