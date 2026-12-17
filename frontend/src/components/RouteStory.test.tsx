import { render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { RouteStory } from "./RouteStory";

type ObserverCallback = (entries: Array<{ isIntersecting: boolean }>) => void;

let observerCallback: ObserverCallback | null = null;
let frames: FrameRequestCallback[] = [];

function mockMatchMedia(matches: (query: string) => boolean) {
  vi.stubGlobal("matchMedia", (query: string) => ({
    matches: matches(query),
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  }));
}

function installScrollMocks(top: number) {
  vi.stubGlobal(
    "IntersectionObserver",
    class {
      constructor(cb: ObserverCallback) {
        observerCallback = cb;
      }
      observe() {}
      disconnect() {}
    },
  );
  vi.stubGlobal("requestAnimationFrame", (cb: FrameRequestCallback) => frames.push(cb));
  vi.stubGlobal("cancelAnimationFrame", vi.fn());
  Object.assign(SVGElement.prototype, {
    getTotalLength: () => 100,
    getPointAtLength: (d: number) => ({ x: d, y: 10 }),
  });
  vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockReturnValue({
    top,
    height: 4000,
  } as DOMRect);
  vi.stubGlobal("innerHeight", 1000);
}

function runFrame() {
  const pending = frames;
  frames = [];
  pending.forEach((cb) => cb(0));
}

beforeEach(() => {
  observerCallback = null;
  frames = [];
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("RouteStory", () => {
  it("shows every step, fully drawn, when the scroll loop cannot run", () => {
    render(<RouteStory language="fr" />);

    const section = screen.getByRole("region", { name: "Du message aux deux plans" });
    expect(section).not.toHaveAttribute("data-live");
    expect(within(section).getAllByRole("listitem")).toHaveLength(5);
    expect(screen.getByRole("img", { name: /calculateur/ })).toBeInTheDocument();
  });

  it("speaks English when asked", () => {
    render(<RouteStory language="en" />);
    expect(screen.getByRole("heading", { name: "From your message to two plans" })).toBeInTheDocument();
  });

  it("stays static under reduced motion", () => {
    mockMatchMedia((q) => q.includes("reduce"));
    installScrollMocks(0);
    render(<RouteStory language="fr" />);
    expect(observerCallback).toBeNull();
    expect(screen.getByRole("region", { name: "Du message aux deux plans" })).not.toHaveAttribute(
      "data-live",
    );
  });

  it("draws the path as the stage scrolls and highlights the current step", () => {
    mockMatchMedia(() => false);
    installScrollMocks(-1500);
    const { container } = render(<RouteStory language="fr" />);

    const section = screen.getByRole("region", { name: "Du message aux deux plans" });
    expect(section).toHaveAttribute("data-live");

    observerCallback?.([{ isIntersecting: true }]);
    runFrame();

    const steps = within(section).getAllByRole("listitem");
    expect(steps.filter((li) => li.hasAttribute("data-active"))).toHaveLength(1);
    expect(container.querySelector("[data-readout]")?.textContent).toMatch(/^0[1-5]$/);

    const first = container.querySelector<SVGPathElement>('path[data-leg="0"]');
    expect(first?.style.strokeDashoffset).toBe("0");
    expect(container.querySelector('[data-node-leg="0"]')).toHaveAttribute("data-on");

    runFrame();
    observerCallback?.([{ isIntersecting: false }]);
    expect(cancelAnimationFrame).toHaveBeenCalled();
  });

  it("switches to a vertical diagram on narrow screens", () => {
    mockMatchMedia((q) => q.includes("max-width"));
    const { container } = render(<RouteStory language="fr" />);
    expect(container.querySelector("svg")).toHaveAttribute("viewBox", "0 0 400 640");
  });
});
