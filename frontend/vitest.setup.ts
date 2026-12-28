import "@testing-library/jest-dom/vitest";

import { cleanup } from "@testing-library/react";
import { afterEach, beforeEach, vi } from "vitest";

// No test reaches the network: a component that asks for data gets "unreachable".
beforeEach(() => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("no network in tests")));
});

afterEach(() => {
  cleanup();
});
