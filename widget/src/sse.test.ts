import { describe, expect, it } from "vitest";

import { SseParser } from "./sse";

describe("SseParser", () => {
  it("reads several events from one chunk", () => {
    const parser = new SseParser();

    const events = parser.push(
      'event: token\ndata: {"text": "Olá"}\n\nevent: done\ndata: {"answered": true}\n\n',
    );

    expect(events).toEqual([
      { name: "token", data: { text: "Olá" } },
      { name: "done", data: { answered: true } },
    ]);
  });

  it("waits for the rest of an event split across chunks", () => {
    const parser = new SseParser();

    expect(parser.push('event: token\ndata: {"te')).toEqual([]);
    expect(parser.push('xt": "Olá"}\n')).toEqual([]);
    expect(parser.push("\n")).toEqual([{ name: "token", data: { text: "Olá" } }]);
  });

  it("accepts Windows line endings", () => {
    const parser = new SseParser();

    expect(parser.push('event: done\r\ndata: {"answered": false}\r\n\r\n')).toEqual([
      { name: "done", data: { answered: false } },
    ]);
  });
});
