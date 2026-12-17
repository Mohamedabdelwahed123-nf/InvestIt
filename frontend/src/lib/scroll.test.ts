import { describe, expect, it } from "vitest";

import { clamp, easeOutCubic, pinProgress, range } from "./scroll";

describe("clamp", () => {
  it("keeps values inside 0..1 by default", () => {
    expect(clamp(-0.5)).toBe(0);
    expect(clamp(0.4)).toBe(0.4);
    expect(clamp(3)).toBe(1);
  });

  it("accepts custom bounds", () => {
    expect(clamp(12, 0, 4)).toBe(4);
  });
});

describe("range", () => {
  it("maps a value to its position between two bounds", () => {
    expect(range(0.5, 0, 1)).toBe(0.5);
    expect(range(0.3, 0.2, 0.4)).toBeCloseTo(0.5);
  });

  it("clamps outside the window", () => {
    expect(range(0.1, 0.2, 0.4)).toBe(0);
    expect(range(0.9, 0.2, 0.4)).toBe(1);
  });
});

describe("easeOutCubic", () => {
  it("starts at 0, ends at 1 and moves fast early", () => {
    expect(easeOutCubic(0)).toBe(0);
    expect(easeOutCubic(1)).toBe(1);
    expect(easeOutCubic(0.5)).toBeGreaterThan(0.5);
  });
});

describe("pinProgress", () => {
  it("is 0 when the section top meets the viewport top", () => {
    expect(pinProgress(0, 3000, 1000)).toBe(0);
  });

  it("is 1 when the pinned child is about to unpin", () => {
    expect(pinProgress(-2000, 3000, 1000)).toBe(1);
  });

  it("is halfway in the middle of the stage", () => {
    expect(pinProgress(-1000, 3000, 1000)).toBeCloseTo(0.5);
  });

  it("never divides by zero for a section no taller than the viewport", () => {
    expect(pinProgress(-10, 800, 1000)).toBe(1);
  });
});
