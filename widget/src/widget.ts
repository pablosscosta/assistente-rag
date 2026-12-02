import { ChatError, fetchBotInfo, streamChat, type ChatMessage, type Source } from "./api";
import { el } from "./dom";
import { messages } from "./messages";
import { styles } from "./styles";

export const TAG_NAME = "assistente-rag-chat";
/** Free hosting sleeps when idle; past this delay the visitor is told why it is slow. */
export const WAKE_UP_NOTICE_DELAY_MS = 3000;
/** Same limits as the API (CHAT_MAX_QUESTION_CHARS, CHAT_MAX_HISTORY_MESSAGES). */
export const MAX_QUESTION_CHARS = 500;
const MAX_HISTORY_MESSAGES = 6;

interface Parts {
  launcher: HTMLButtonElement;
  panel: HTMLElement;
  log: HTMLElement;
  suggestions: HTMLElement;
  status: HTMLElement;
  form: HTMLFormElement;
  input: HTMLTextAreaElement;
  send: HTMLButtonElement;
  formError: HTMLElement;
}

/**
 * <assistente-rag-chat bot="loja" api="https://api.exemplo.com" heading="…" color="#0f766e">
 * A floating button that opens a chat panel, isolated from the host page by Shadow DOM.
 */
export class AssistantWidget extends HTMLElement {
  private parts: Parts | null = null;
  private history: ChatMessage[] = [];
  private botInfoRequested = false;

  connectedCallback(): void {
    if (this.parts !== null) return;
    const root = this.attachShadow({ mode: "open" });
    const color = this.getAttribute("color");
    if (color) this.style.setProperty("--assistente-rag-accent", color);
    this.parts = this.render(root);
  }

  private get apiUrl(): string {
    return (this.getAttribute("api") ?? "").replace(/\/+$/, "");
  }

  private render(root: ShadowRoot): Parts {
    const title = this.getAttribute("heading") ?? messages.defaultTitle;
    const panelId = "assistente-rag-panel";
    const inputId = "assistente-rag-question";

    const launcher = el("button", {
      class: "launcher",
      type: "button",
      "aria-label": messages.open,
      "aria-expanded": "false",
      "aria-controls": panelId,
    });
    launcher.append(title);

    const close = el("button", { class: "close", type: "button", "aria-label": messages.close }, [
      "×",
    ]);
    const suggestions = el("div", {
      class: "suggestions",
      role: "group",
      "aria-label": messages.suggestions,
      hidden: "",
    });
    const log = el("div", { class: "log", role: "log", "aria-live": "polite" }, [
      el("div", { class: "message assistant" }, [el("p", {}, [messages.greeting])]),
      suggestions,
    ]);
    const status = el("p", { class: "status", "aria-live": "polite", hidden: "" });
    const input = el("textarea", { id: inputId, rows: "2", placeholder: messages.placeholder });
    const send = el("button", { class: "send", type: "submit" }, [messages.send]);
    const formError = el("p", { class: "form-error", role: "alert", hidden: "" });
    const form = el("form", { class: "form" }, [
      el("label", { class: "visually-hidden", for: inputId }, [messages.placeholder]),
      el("div", { class: "row" }, [input, send]),
      formError,
    ]);
    const panel = el(
      "section",
      { class: "panel", id: panelId, role: "dialog", "aria-label": title, hidden: "" },
      [el("header", { class: "header" }, [el("h2", {}, [title]), close]), log, status, form],
    );
    // A wrapper element (not the shadow root itself) holds the UI, so it can be queried as a unit.
    root.append(el("style", {}, [styles]), el("div", { class: "root" }, [launcher, panel]));

    launcher.addEventListener("click", () => {
      this.open();
    });
    close.addEventListener("click", () => {
      this.close();
    });
    panel.addEventListener("keydown", (event) => {
      if (event.key === "Escape") this.close();
    });
    input.addEventListener("keydown", (event) => {
      // Enter sends; Shift+Enter breaks the line.
      if (event.key === "Enter" && !event.shiftKey) {
        event.preventDefault();
        form.requestSubmit();
      }
    });
    input.addEventListener("input", () => {
      formError.hidden = true;
    });
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      void this.ask(input.value.trim());
    });

    return { launcher, panel, log, suggestions, status, form, input, send, formError };
  }

  private open(): void {
    const parts = this.requireParts();
    parts.panel.hidden = false;
    parts.launcher.hidden = true;
    parts.launcher.setAttribute("aria-expanded", "true");
    parts.input.focus();
    // Fetched on the first open, not on page load: opening the panel shows the visitor is
    // about to ask, and the request starts waking up a sleeping server early.
    if (!this.botInfoRequested) {
      this.botInfoRequested = true;
      void this.loadSuggestions();
    }
  }

  private async loadSuggestions(): Promise<void> {
    const { suggestions } = this.requireParts();
    try {
      const info = await fetchBotInfo(this.apiUrl, this.getAttribute("bot") ?? "");
      if (this.history.length > 0) return;
      suggestions.replaceChildren(
        ...info.suggested_questions.map((question) => {
          const button = el("button", { class: "suggestion", type: "button" }, [question]);
          button.addEventListener("click", () => {
            void this.ask(question);
          });
          return button;
        }),
      );
      suggestions.hidden = info.suggested_questions.length === 0;
    } catch (error) {
      // Suggestions are optional: the visitor can still type a question.
      console.warn(messages.suggestionsUnavailable, error);
    }
  }

  private close(): void {
    const parts = this.requireParts();
    parts.panel.hidden = true;
    parts.launcher.hidden = false;
    parts.launcher.setAttribute("aria-expanded", "false");
    parts.launcher.focus();
  }

  private async ask(question: string): Promise<void> {
    const parts = this.requireParts();
    const problem = validate(question);
    if (problem !== null) {
      parts.formError.textContent = problem;
      parts.formError.hidden = false;
      return;
    }

    this.setBusy(true);
    parts.input.value = "";
    parts.suggestions.hidden = true;
    this.appendMessage("user", question);
    // The answer bubble stays hidden until there is something to show in it.
    const answer = this.appendMessage("assistant", "");
    answer.element.hidden = true;
    const progress = this.showProgress();
    let text = "";

    try {
      await streamChat(
        {
          apiUrl: this.apiUrl,
          bot: this.getAttribute("bot") ?? "",
          question,
          history: this.history,
        },
        {
          onSources: (sources) => {
            // The server is awake; the model may still take a while before writing.
            progress.serverAnswered();
            renderSources(answer.sources, sources);
            answer.element.hidden = sources.length === 0;
          },
          onToken: (piece) => {
            progress.stop();
            answer.element.hidden = false;
            text += piece;
            answer.text.textContent = text;
            this.scrollToEnd();
          },
        },
      );
      this.remember(question, text);
    } catch (error) {
      if (!(error instanceof ChatError)) console.error(error);
      answer.element.classList.add("error");
      answer.element.hidden = false;
      answer.text.textContent =
        error instanceof ChatError ? error.message : messages.unexpectedError;
    } finally {
      progress.stop();
      this.setBusy(false);
      parts.input.focus();
    }
  }

  private remember(question: string, answer: string): void {
    this.history = [
      ...this.history,
      { role: "user" as const, content: question },
      { role: "assistant" as const, content: answer },
    ].slice(-MAX_HISTORY_MESSAGES);
  }

  /**
   * "Thinking…" until the first piece of text. If the server sends nothing at all for a few
   * seconds, it is probably waking up (free hosting sleeps when idle), so the notice says so.
   */
  private showProgress(): { serverAnswered: () => void; stop: () => void } {
    const { status } = this.requireParts();
    status.textContent = messages.thinking;
    status.hidden = false;
    const timer = setTimeout(() => {
      status.textContent = messages.wakingUp;
    }, WAKE_UP_NOTICE_DELAY_MS);
    return {
      serverAnswered: () => {
        clearTimeout(timer);
        status.textContent = messages.thinking;
      },
      stop: () => {
        clearTimeout(timer);
        status.hidden = true;
      },
    };
  }

  private appendMessage(
    role: ChatMessage["role"],
    content: string,
  ): { element: HTMLElement; text: HTMLElement; sources: HTMLElement } {
    const text = el("p", {}, [content]);
    const sources = el("div", { class: "sources", hidden: "" });
    const element = el("div", { class: `message ${role}` }, [text, sources]);
    this.requireParts().log.append(element);
    this.scrollToEnd();
    return { element, text, sources };
  }

  private setBusy(busy: boolean): void {
    const { input, send, log } = this.requireParts();
    input.disabled = busy;
    send.disabled = busy;
    log.setAttribute("aria-busy", String(busy));
  }

  private scrollToEnd(): void {
    const { log } = this.requireParts();
    log.scrollTop = log.scrollHeight;
  }

  private requireParts(): Parts {
    if (this.parts === null) throw new Error("O widget ainda não foi montado na página.");
    return this.parts;
  }
}

declare global {
  interface HTMLElementTagNameMap {
    "assistente-rag-chat": AssistantWidget;
  }
}

function validate(question: string): string | null {
  if (question === "") return messages.emptyQuestion;
  if (question.length > MAX_QUESTION_CHARS) return messages.questionTooLong(MAX_QUESTION_CHARS);
  return null;
}

function renderSources(container: HTMLElement, sources: Source[]): void {
  container.replaceChildren();
  if (sources.length === 0) return;
  container.append(
    messages.sources,
    el(
      "ol",
      {},
      sources.map((source) => el("li", {}, [`[${source.number}] ${source.label}`])),
    ),
  );
  container.hidden = false;
}
