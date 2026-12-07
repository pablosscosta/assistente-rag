import { messages } from "./messages";
import { SseParser, type SseEvent } from "./sse";

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
}

export interface Source {
  number: number;
  label: string;
  source_path: string;
}

export interface ChatHandlers {
  /** Called once per answer, before any text; empty when nothing relevant was found. */
  onSources: (sources: Source[]) => void;
  onToken: (text: string) => void;
}

export interface ChatRequest {
  apiUrl: string;
  bot: string;
  question: string;
  history: ChatMessage[];
  signal?: AbortSignal;
}

export interface BotInfo {
  name: string;
  suggested_questions: string[];
}

/** An error whose message can be shown to the visitor as is. */
export class ChatError extends Error {}

/** The bot's name and suggested questions, shown before the first question. */
export async function fetchBotInfo(apiUrl: string, bot: string): Promise<BotInfo> {
  const response = await fetch(`${apiUrl}/api/bots/${encodeURIComponent(bot)}/`);
  if (!response.ok) {
    throw new ChatError(await readErrorMessage(response));
  }
  return (await response.json()) as BotInfo;
}

export async function streamChat(request: ChatRequest, handlers: ChatHandlers): Promise<void> {
  const response = await post(request);
  if (!response.ok) {
    throw new ChatError(await readErrorMessage(response));
  }
  if (response.body === null) {
    throw new ChatError(messages.unexpectedError);
  }

  const parser = new SseParser();
  const decoder = new TextDecoder();
  const reader = response.body.getReader();
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    for (const event of parser.push(decoder.decode(value, { stream: true }))) {
      if (handleEvent(event, handlers) === "done") return;
    }
  }
  // The stream ended without a "done" event: the connection dropped mid-answer.
  throw new ChatError(messages.networkError);
}

async function post(request: ChatRequest): Promise<Response> {
  const url = `${request.apiUrl}/api/bots/${encodeURIComponent(request.bot)}/chat`;
  try {
    return await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question: request.question, history: request.history }),
      signal: request.signal ?? null,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new ChatError(messages.networkError);
  }
}

async function readErrorMessage(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as { error?: unknown };
    return typeof body.error === "string" ? body.error : messages.unexpectedError;
  } catch {
    return messages.unexpectedError;
  }
}

function handleEvent(event: SseEvent, handlers: ChatHandlers): "done" | "continue" {
  const data = event.data as Record<string, unknown>;
  switch (event.name) {
    case "sources":
      handlers.onSources(data.sources as Source[]);
      return "continue";
    case "token":
      handlers.onToken(String(data.text));
      return "continue";
    case "error":
      throw new ChatError(
        typeof data.message === "string" ? data.message : messages.unexpectedError,
      );
    case "done":
      return "done";
    default:
      return "continue";
  }
}
