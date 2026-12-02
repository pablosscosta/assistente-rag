import { describe, expect, it, vi } from "vitest";

import { messages } from "./messages";
import { mountFromScript } from "./mount";
import { TAG_NAME } from "./widget";

function script(attributes: Record<string, string>): HTMLScriptElement {
  const element = document.createElement("script");
  for (const [name, value] of Object.entries(attributes)) {
    element.setAttribute(name, value);
  }
  return element;
}

describe("mountFromScript", () => {
  it("adds the widget configured by the script's data attributes", () => {
    const widget = mountFromScript(
      script({
        src: "https://cdn.exemplo.test/widget.js",
        "data-bot": "clinica",
        "data-api": "https://api.exemplo.test",
        "data-title": "Clínica Bem-Estar",
        "data-color": "#2563eb",
      }),
    );

    expect(document.body.querySelector(TAG_NAME)).toBe(widget);
    expect(widget?.getAttribute("bot")).toBe("clinica");
    expect(widget?.getAttribute("api")).toBe("https://api.exemplo.test");
    expect(widget?.getAttribute("heading")).toBe("Clínica Bem-Estar");
  });

  it("talks to the server the script was loaded from by default", () => {
    const widget = mountFromScript(
      script({ src: "https://api.exemplo.test/widget.js", "data-bot": "livraria" }),
    );

    expect(widget?.getAttribute("api")).toBe("https://api.exemplo.test");
  });

  it("explains the missing data-bot instead of failing silently", () => {
    const error = vi.spyOn(console, "error").mockImplementation(() => undefined);

    expect(mountFromScript(script({ src: "https://api.exemplo.test/widget.js" }))).toBeNull();
    expect(error).toHaveBeenCalledWith(messages.missingBot);
    expect(document.body.querySelector(TAG_NAME)).toBeNull();
  });
});
