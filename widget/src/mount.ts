import { messages } from "./messages";
import { AssistantWidget, TAG_NAME } from "./widget";

/** Reads the <script> tag's data-* attributes and adds the widget to the page. */
export function mountFromScript(script: HTMLScriptElement | null): AssistantWidget | null {
  const bot = script?.dataset.bot;
  if (script === null || !bot) {
    console.error(messages.missingBot);
    return null;
  }
  if (!customElements.get(TAG_NAME)) customElements.define(TAG_NAME, AssistantWidget);

  const widget = document.createElement(TAG_NAME);
  widget.setAttribute("bot", bot);
  widget.setAttribute("api", script.dataset.api ?? new URL(script.src, location.href).origin);
  if (script.dataset.title) widget.setAttribute("heading", script.dataset.title);
  if (script.dataset.color) widget.setAttribute("color", script.dataset.color);
  document.body.append(widget);
  return widget;
}
