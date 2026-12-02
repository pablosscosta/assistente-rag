import { resolve } from "node:path";

import { defineConfig } from "vitest/config";

export default defineConfig({
  // `npm run dev` serves the demo pages, which load the widget straight from src/.
  server: { port: 5173, strictPort: true },
  build: {
    // One self-contained file that any site loads with a <script> tag (ADR 0001).
    lib: {
      entry: resolve(import.meta.dirname, "src/main.ts"),
      name: "AssistenteRag",
      formats: ["iife"],
      fileName: () => "widget.js",
    },
  },
  test: {
    environment: "jsdom",
    setupFiles: ["./src/test/setup.ts"],
    restoreMocks: true,
  },
});
