import { fireEvent, within } from "@testing-library/dom";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { afterEach, describe, expect, it, vi } from "vitest";

import { messages } from "./messages";
import { API_URL, answerEvents, botInfoUrl, chatUrl, server, sseResponse } from "./test/server";
import { AssistantWidget, MAX_QUESTION_CHARS, TAG_NAME, WAKE_UP_NOTICE_DELAY_MS } from "./widget";

if (!customElements.get(TAG_NAME)) customElements.define(TAG_NAME, AssistantWidget);

/*
 * The widget lives in a Shadow DOM, where jsdom and user-event fall short:
 * - jsdom keeps stale computed styles after attribute changes, which breaks role queries and
 *   toBeVisible once the panel opens, so tests query by label or text and check `hidden`;
 * - user-event sends keys to document.activeElement (the host element) and misses value
 *   changes made by code, so typing uses fireEvent on the textarea, which runs the same
 *   handlers the browser does. Clicks still go through user-event.
 */

function renderWidget(attributes: Record<string, string> = {}) {
  const widget = document.createElement(TAG_NAME);
  for (const [name, value] of Object.entries({ bot: "livraria", api: API_URL, ...attributes })) {
    widget.setAttribute(name, value);
  }
  document.body.append(widget);
  const root = widget.shadowRoot?.querySelector<HTMLElement>(".root");
  if (!root) throw new Error("O widget deveria montar a interface no Shadow DOM.");
  const view = within(root);
  return { widget, view, input: () => view.getByPlaceholderText(messages.placeholder) };
}

/** Focus inside a shadow root: from the outside, document.activeElement is the widget itself. */
function focused(widget: HTMLElement): Element | null | undefined {
  return widget.shadowRoot?.activeElement;
}

function typeAndSend(input: HTMLElement, text: string): void {
  fireEvent.input(input, { target: { value: text } });
  fireEvent.keyDown(input, { key: "Enter" });
}

async function openAndAsk(question: string) {
  const rendered = renderWidget();
  await userEvent.setup().click(rendered.view.getByRole("button", { name: messages.open }));
  typeAndSend(rendered.input(), question);
  return rendered;
}

afterEach(() => {
  vi.useRealTimers();
});

describe("assistant widget", () => {
  it("opens a dialog focused on the question and closes with Escape", async () => {
    const { widget, view, input } = renderWidget({ heading: "Livraria Página Viva" });
    const launcher = view.getByRole("button", { name: messages.open });

    await userEvent.setup().click(launcher);

    const dialog = view.getByLabelText("Livraria Página Viva");
    expect(dialog).toHaveAttribute("role", "dialog");
    expect(dialog).not.toHaveAttribute("hidden");
    expect(launcher).toHaveAttribute("aria-expanded", "true");
    expect(focused(widget)).toBe(input());

    fireEvent.keyDown(input(), { key: "Escape" });

    expect(dialog).toHaveAttribute("hidden");
    expect(launcher).toHaveAttribute("aria-expanded", "false");
    expect(focused(widget)).toBe(launcher);
  });

  it("shows the question, the streamed answer and its sources", async () => {
    server.use(http.post(chatUrl("livraria"), () => sseResponse(answerEvents)));

    const { view, input } = await openAndAsk("Posso trocar um livro?");

    expect(await view.findByText("Sim, em até 30 dias [1].")).toBeInTheDocument();
    expect(view.getByText("Posso trocar um livro?")).toBeInTheDocument();
    expect(view.getByText("[1] Trocas > Prazo")).toBeInTheDocument();
    expect(input()).toHaveValue("");
    expect(input()).toBeEnabled();
  });

  it("sends the previous question and answer along with a follow-up", async () => {
    const bodies: unknown[] = [];
    server.use(
      http.post(chatUrl("livraria"), async ({ request }) => {
        bodies.push(await request.json());
        return sseResponse(answerEvents);
      }),
    );
    const { view, input } = await openAndAsk("Qual o prazo de troca?");
    await view.findByText("Sim, em até 30 dias [1].");

    typeAndSend(input(), "E sem nota?");
    await view.findByText("E sem nota?");
    await vi.waitFor(() => {
      expect(bodies).toHaveLength(2);
    });

    expect(bodies[1]).toEqual({
      question: "E sem nota?",
      history: [
        { role: "user", content: "Qual o prazo de troca?" },
        { role: "assistant", content: "Sim, em até 30 dias [1]." },
      ],
    });
  });

  it("shows a 'not found' answer without a sources list", async () => {
    server.use(
      http.post(chatUrl("livraria"), () =>
        sseResponse([
          ["sources", { sources: [] }],
          ["token", { text: "Não encontrei essa informação." }],
          ["done", { answered: false }],
        ]),
      ),
    );

    const { view } = await openAndAsk("Previsão do tempo?");

    expect(await view.findByText("Não encontrei essa informação.")).toBeInTheDocument();
    expect(view.queryByText(messages.sources)).not.toBeInTheDocument();
  });

  it("shows the API's message when the visitor is rate limited", async () => {
    server.use(
      http.post(chatUrl("livraria"), () =>
        HttpResponse.json({ error: "Muitas perguntas em pouco tempo." }, { status: 429 }),
      ),
    );

    const { view, input } = await openAndAsk("Posso trocar?");

    expect(await view.findByText("Muitas perguntas em pouco tempo.")).toBeInTheDocument();
    expect(input()).toBeEnabled();
  });

  it("does not send an empty or too long question", async () => {
    const { view, input } = renderWidget();
    await userEvent.setup().click(view.getByRole("button", { name: messages.open }));

    typeAndSend(input(), "   ");
    const alert = view.getByText(messages.emptyQuestion);
    expect(alert).toHaveAttribute("role", "alert");
    expect(alert).not.toHaveAttribute("hidden");

    typeAndSend(input(), "x".repeat(MAX_QUESTION_CHARS + 1));
    expect(alert).toHaveTextContent(messages.questionTooLong(MAX_QUESTION_CHARS));
    // No request was made: MSW fails the test on any request without a handler.
  });

  it("hides the validation message as soon as the visitor edits the question", async () => {
    const { view, input } = renderWidget();
    await userEvent.setup().click(view.getByRole("button", { name: messages.open }));
    typeAndSend(input(), "");

    fireEvent.input(input(), { target: { value: "P" } });

    expect(view.getByText(messages.emptyQuestion)).toHaveAttribute("hidden");
  });

  it("renders the answer as text, never as HTML", async () => {
    const html = '<img src="x" onerror="alert(1)">';
    server.use(
      http.post(chatUrl("livraria"), () =>
        sseResponse([
          ["sources", { sources: [{ number: 1, label: html, source_path: "docs/x.md" }] }],
          ["token", { text: html }],
          ["done", { answered: true }],
        ]),
      ),
    );

    const { widget, view } = await openAndAsk("Teste");

    expect(await view.findByText(html)).toBeInTheDocument();
    expect(widget.shadowRoot?.querySelector("img")).toBeNull();
  });

  it("explains the delay when the server takes long to start answering", async () => {
    let release: () => void = () => undefined;
    const released = new Promise<void>((resolve) => {
      release = resolve;
    });
    server.use(
      http.post(chatUrl("livraria"), async () => {
        await released;
        return sseResponse(answerEvents);
      }),
    );
    const { view, input } = renderWidget();
    await userEvent.setup().click(view.getByRole("button", { name: messages.open }));
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });

    typeAndSend(input(), "Posso trocar?");

    const status = view.getByText(messages.thinking);
    expect(status).not.toHaveAttribute("hidden");
    vi.advanceTimersByTime(WAKE_UP_NOTICE_DELAY_MS);
    expect(status).toHaveTextContent(messages.wakingUp);

    release();
    expect(await view.findByText("Sim, em até 30 dias [1].")).toBeInTheDocument();
    expect(status).toHaveAttribute("hidden");
  });

  it("keeps saying it is thinking after the sources arrive, until the text starts", async () => {
    const encoder = new TextEncoder();
    let stream: ReadableStreamDefaultController<Uint8Array> | undefined;
    const send = (name: string, data: unknown) =>
      stream?.enqueue(encoder.encode(`event: ${name}\ndata: ${JSON.stringify(data)}\n\n`));
    server.use(
      http.post(
        chatUrl("livraria"),
        () =>
          new HttpResponse(
            new ReadableStream<Uint8Array>({
              start(controller) {
                stream = controller;
              },
            }),
            { headers: { "Content-Type": "text/event-stream" } },
          ),
      ),
    );
    const { view } = await openAndAsk("Posso trocar?");
    const status = view.getByText(messages.thinking);

    await vi.waitFor(() => {
      expect(stream).toBeDefined();
    });
    send("sources", { sources: [{ number: 1, label: "Trocas > Prazo", source_path: "x.md" }] });
    await view.findByText("[1] Trocas > Prazo");
    expect(status).not.toHaveAttribute("hidden");
    expect(status).toHaveTextContent(messages.thinking);

    send("token", { text: "Sim." });
    send("done", { answered: true });
    stream?.close();
    expect(await view.findByText("Sim.")).toBeInTheDocument();
    expect(status).toHaveAttribute("hidden");
  });

  it("offers the bot's suggested questions and asks one when clicked", async () => {
    const bodies: unknown[] = [];
    server.use(
      http.get(botInfoUrl("livraria"), () =>
        HttpResponse.json({
          name: "Livraria",
          suggested_questions: ["Quanto custa o frete?", "Posso trocar um livro?"],
        }),
      ),
      http.post(chatUrl("livraria"), async ({ request }) => {
        bodies.push(await request.json());
        return sseResponse(answerEvents);
      }),
    );
    const { view } = renderWidget();
    const user = userEvent.setup();
    await user.click(view.getByRole("button", { name: messages.open }));

    const suggestion = await view.findByText("Quanto custa o frete?");
    await user.click(suggestion);

    expect(await view.findByText("Sim, em até 30 dias [1].")).toBeInTheDocument();
    expect(bodies).toEqual([{ question: "Quanto custa o frete?", history: [] }]);
    expect(view.getByLabelText(messages.suggestions)).toHaveAttribute("hidden");
  });

  it("still works when the suggestions cannot be loaded", async () => {
    const warn = vi.spyOn(console, "warn").mockImplementation(() => undefined);
    server.use(
      http.get(botInfoUrl("livraria"), () => HttpResponse.json({ error: "x" }, { status: 500 })),
      http.post(chatUrl("livraria"), () => sseResponse(answerEvents)),
    );

    const { view } = await openAndAsk("Posso trocar?");

    expect(await view.findByText("Sim, em até 30 dias [1].")).toBeInTheDocument();
    expect(warn).toHaveBeenCalledWith(messages.suggestionsUnavailable, expect.anything());
    expect(view.getByLabelText(messages.suggestions)).toHaveAttribute("hidden");
  });

  it("uses the accent color given by the site", () => {
    const { widget } = renderWidget({ color: "#7c3aed" });

    expect(widget.style.getPropertyValue("--assistente-rag-accent")).toBe("#7c3aed");
  });
});
