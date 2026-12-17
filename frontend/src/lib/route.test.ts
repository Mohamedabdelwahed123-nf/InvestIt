import { describe, expect, it } from "vitest";

import { LEG_COUNT, NODE_KEYS, buildRoute, type Orientation } from "./route";

const ORIENTATIONS: readonly Orientation[] = ["horizontal", "vertical"];

function numbersIn(d: string): number[] {
  return (d.match(/-?\d+(\.\d+)?/g) ?? []).map(Number);
}

describe("buildRoute", () => {
  it.each(ORIENTATIONS)("draws every leg in the %s layout", (orientation) => {
    const route = buildRoute(orientation);
    const legs = new Set(route.paths.map((p) => p.leg));
    expect(legs.size).toBe(LEG_COUNT);
    expect([...legs].sort()).toEqual([0, 1, 2, 3, 4]);
  });

  it.each(ORIENTATIONS)("keeps every point inside the %s viewBox", (orientation) => {
    const { width, height, paths, nodes } = buildRoute(orientation);
    for (const path of paths) {
      expect(path.d.startsWith("M")).toBe(true);
      const nums = numbersIn(path.d);
      for (let i = 0; i < nums.length; i += 2) {
        expect(nums[i]).toBeGreaterThanOrEqual(0);
        expect(nums[i]).toBeLessThanOrEqual(width);
        expect(nums[i + 1]).toBeGreaterThanOrEqual(0);
        expect(nums[i + 1]).toBeLessThanOrEqual(height);
      }
    }
    for (const node of nodes) {
      expect(node.x).toBeGreaterThan(0);
      expect(node.x).toBeLessThan(width);
      expect(node.y).toBeGreaterThan(0);
      expect(node.y).toBeLessThan(height);
    }
  });

  it("places one node per key, in order", () => {
    const { nodes } = buildRoute("horizontal");
    expect(nodes.map((n) => n.key)).toEqual(NODE_KEYS);
  });

  it("runs left to right when horizontal and top to bottom when vertical", () => {
    const h = buildRoute("horizontal").nodes;
    const v = buildRoute("vertical").nodes;
    expect(h[0].x).toBeLessThan(h[h.length - 1].x);
    expect(v[0].y).toBeLessThan(v[v.length - 1].y);
  });

  it("gives the growth plan a wider range of outcomes than the cautious plan", () => {
    const { paths } = buildRoute("horizontal");
    const spread = (tone: string) => {
      const ends = paths
        .filter((p) => p.leg === 2 && p.tone === tone)
        .map((p) => numbersIn(p.d).at(-1) ?? 0);
      return Math.max(...ends) - Math.min(...ends);
    };
    expect(spread("growth")).toBeGreaterThan(spread("cautious"));
  });

  it("puts a rider only on the main line of each branch", () => {
    const { paths } = buildRoute("vertical");
    const riders = paths.filter((p) => p.rider);
    expect(riders.map((p) => p.leg)).toEqual([0, 1, 1, 2, 2, 3, 3, 4]);
  });
});
