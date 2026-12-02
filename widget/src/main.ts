/**
 * Entry point of widget.js. A site embeds the assistant with one tag:
 *
 *   <script src="https://<api>/widget.js" data-bot="loja" defer></script>
 *
 * Optional attributes: data-api (defaults to the script's own origin), data-title, data-color.
 */
import { mountFromScript } from "./mount";

// document.currentScript is null for module scripts (the dev server), hence the fallback.
const script =
  (document.currentScript as HTMLScriptElement | null) ??
  document.querySelector<HTMLScriptElement>("script[data-bot]");

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", () => mountFromScript(script));
} else {
  mountFromScript(script);
}
