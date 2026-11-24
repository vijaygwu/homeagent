// Runs before every test file.
import { cleanup } from "@testing-library/react";
import { afterEach, vi } from "vitest";

// The API client uses relative URLs ("/api/me"). A browser resolves them
// against the page; Node's Request rejects them, so resolve them here.
const NodeRequest = globalThis.Request;
class PageRequest extends NodeRequest {
  constructor(input: RequestInfo | URL, init?: RequestInit) {
    super(
      typeof input === "string" ? new URL(input, "http://localhost") : input,
      init,
    );
  }
}
globalThis.Request = PageRequest;

afterEach(async () => {
  cleanup();
  // Imported here, not at the top: the client captures Request when it is
  // created, which must happen after the replacement above.
  const { queryClient } = await import("../api/client");
  queryClient.clear();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});
