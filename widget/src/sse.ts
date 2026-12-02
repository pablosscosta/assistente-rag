/** A named Server-Sent Event with its JSON payload, as sent by the chat API (ADR 0009). */
export interface SseEvent {
  name: string;
  data: unknown;
}

/**
 * Incremental parser: network chunks can end anywhere, even mid-event, so text is buffered
 * until a blank line closes each event.
 */
export class SseParser {
  private buffer = "";

  push(chunk: string): SseEvent[] {
    this.buffer += chunk.replaceAll("\r\n", "\n");
    const blocks = this.buffer.split("\n\n");
    this.buffer = blocks.pop() ?? "";
    return blocks.filter((block) => block.trim() !== "").map(parseBlock);
  }
}

function parseBlock(block: string): SseEvent {
  let name = "message";
  const dataLines: string[] = [];
  for (const line of block.split("\n")) {
    if (line.startsWith("event:")) {
      name = line.slice("event:".length).trim();
    } else if (line.startsWith("data:")) {
      dataLines.push(line.slice("data:".length).trimStart());
    }
  }
  return { name, data: JSON.parse(dataLines.join("\n")) as unknown };
}
