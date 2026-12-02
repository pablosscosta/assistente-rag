/**
 * Styles live inside the Shadow DOM, so the host site's CSS cannot break the widget and the
 * widget cannot leak styles into the site. The host can still set the accent color with the
 * --assistente-rag-accent custom property (or the data-color attribute).
 */
export const styles = `
:host {
  --accent: var(--assistente-rag-accent, #0f766e);
  --text: #1f2933;
  --muted: #52606d;
  --surface: #ffffff;
  --soft: #f1f5f4;
  --border: #d9e2ec;
  --danger: #b42318;
  all: initial;
  position: fixed;
  right: 20px;
  bottom: 20px;
  z-index: 2147483000;
  font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
  font-size: 15px;
  line-height: 1.5;
  color: var(--text);
}
*, *::before, *::after { box-sizing: border-box; }
button { font: inherit; cursor: pointer; }
button:focus-visible, textarea:focus-visible {
  outline: 3px solid color-mix(in srgb, var(--accent) 45%, transparent);
  outline-offset: 2px;
}
.launcher {
  display: flex; align-items: center; gap: 8px;
  padding: 12px 18px; border: 0; border-radius: 999px;
  background: var(--accent); color: #fff; font-weight: 600;
  box-shadow: 0 6px 20px rgb(0 0 0 / 0.18);
}
.panel {
  display: flex; flex-direction: column;
  width: min(380px, calc(100vw - 40px));
  height: min(560px, calc(100vh - 40px));
  background: var(--surface); border: 1px solid var(--border); border-radius: 16px;
  box-shadow: 0 12px 40px rgb(0 0 0 / 0.2); overflow: hidden;
}
.panel[hidden], .launcher[hidden], .status[hidden], .form-error[hidden], .sources[hidden],
.message[hidden], .suggestions[hidden] {
  display: none;
}
.header {
  display: flex; align-items: center; justify-content: space-between;
  padding: 12px 16px; background: var(--accent); color: #fff;
}
.header h2 { margin: 0; font-size: 16px; }
.close {
  border: 0; background: transparent; color: #fff; font-size: 22px; line-height: 1;
  padding: 4px 8px; border-radius: 8px;
}
.log { flex: 1; overflow-y: auto; padding: 16px; display: flex; flex-direction: column; gap: 12px; }
.message { max-width: 88%; padding: 10px 12px; border-radius: 12px; white-space: pre-wrap; }
.message p { margin: 0; }
.user { align-self: flex-end; background: var(--accent); color: #fff; border-bottom-right-radius: 4px; }
.assistant { align-self: flex-start; background: var(--soft); border-bottom-left-radius: 4px; }
.assistant.error { background: #fef3f2; color: var(--danger); }
.suggestions { display: flex; flex-wrap: wrap; gap: 8px; }
.suggestion {
  border: 1px solid var(--accent); border-radius: 999px; background: var(--surface);
  color: var(--accent); padding: 6px 12px; font-size: 14px; text-align: left;
}
.suggestion:disabled { opacity: 0.6; cursor: not-allowed; }
.sources { margin: 8px 0 0; padding: 8px 0 0; border-top: 1px solid var(--border); font-size: 13px; color: var(--muted); }
.sources ol { margin: 4px 0 0; padding-left: 0; list-style: none; }
.status { margin: 0; padding: 0 16px 8px; font-size: 13px; color: var(--muted); }
.form { display: flex; flex-direction: column; gap: 6px; padding: 12px 16px 16px; border-top: 1px solid var(--border); }
.row { display: flex; gap: 8px; }
textarea {
  flex: 1; resize: none; font: inherit; color: inherit;
  padding: 8px 10px; border: 1px solid var(--border); border-radius: 10px;
}
.send { border: 0; border-radius: 10px; padding: 0 14px; background: var(--accent); color: #fff; font-weight: 600; }
.send:disabled, textarea:disabled { opacity: 0.6; cursor: not-allowed; }
.form-error { margin: 0; font-size: 13px; color: var(--danger); }
.visually-hidden {
  position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px;
  overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; border: 0;
}
`;
