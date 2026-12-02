import "@testing-library/jest-dom/vitest";

import { afterAll, afterEach, beforeAll } from "vitest";

import { server } from "./server";

// Any request without a handler fails the test, so no test silently talks to a real API.
beforeAll(() => {
  server.listen({ onUnhandledFrame: "error" });
});

afterEach(() => {
  server.resetHandlers();
  document.body.replaceChildren();
});

afterAll(() => {
  server.close();
});
