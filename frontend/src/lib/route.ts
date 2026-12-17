/**
 * Geometry of the "from your message to two plans" diagram.
 *
 * The route is described once in abstract units (`along` 0..1 down the main axis, `across`
 * -1..1 to either side) and projected onto a wide (desktop) or tall (phone) viewBox. It carries
 * no money figures: the shape tells the method, never an outcome.
 */

export type Orientation = "horizontal" | "vertical";
export type Tone = "ink" | "cautious" | "growth";

export const NODE_KEYS = [
  "you",
  "calc",
  "cautious",
  "growth",
  "pastCautious",
  "pastGrowth",
  "debate",
  "check",
] as const;

export type NodeKey = (typeof NODE_KEYS)[number];

/** Number of legs that draw one after another: questions, fork, past, debate, check. */
export const LEG_COUNT = 5;

interface Point {
  readonly along: number;
  readonly across: number;
}

interface NodeSpec extends Point {
  /** The leg that ends at this node; -1 for the starting point. */
  readonly leg: number;
  readonly tone: Tone;
}

const NODE_SPECS: Readonly<Record<NodeKey, NodeSpec>> = {
  you: { along: 0, across: 0, leg: -1, tone: "ink" },
  calc: { along: 0.24, across: 0, leg: 0, tone: "ink" },
  cautious: { along: 0.45, across: -0.62, leg: 1, tone: "cautious" },
  growth: { along: 0.45, across: 0.62, leg: 1, tone: "growth" },
  pastCautious: { along: 0.68, across: -0.62, leg: 2, tone: "cautious" },
  pastGrowth: { along: 0.68, across: 0.62, leg: 2, tone: "growth" },
  debate: { along: 0.86, across: 0, leg: 3, tone: "ink" },
  check: { along: 1, across: 0, leg: 4, tone: "ink" },
};

/** Bad / average / good spread at the end of each plan's past: Growth varies more. */
const FAN: Readonly<Record<"cautious" | "growth", readonly number[]>> = {
  cautious: [-0.1, 0, 0.1],
  growth: [-0.24, 0, 0.24],
};

interface Frame {
  readonly width: number;
  readonly height: number;
  readonly pad: number;
  readonly half: number;
}

const FRAMES: Readonly<Record<Orientation, Frame>> = {
  horizontal: { width: 1200, height: 520, pad: 60, half: 170 },
  vertical: { width: 400, height: 640, pad: 40, half: 130 },
};

export interface RoutePath {
  readonly leg: number;
  readonly tone: Tone;
  readonly d: string;
  /** Main line of a branch: carries a moving marker while its leg draws. */
  readonly rider: boolean;
}

export interface RouteNode {
  readonly key: NodeKey;
  readonly x: number;
  readonly y: number;
  readonly leg: number;
  readonly tone: Tone;
}

export interface Route {
  readonly orientation: Orientation;
  readonly width: number;
  readonly height: number;
  readonly paths: readonly RoutePath[];
  readonly nodes: readonly RouteNode[];
}

const round = (n: number): number => Math.round(n * 10) / 10;

function project(p: Point, orientation: Orientation): { x: number; y: number } {
  const f = FRAMES[orientation];
  const main = f.pad + p.along * ((orientation === "horizontal" ? f.width : f.height) - 2 * f.pad);
  const cross = (orientation === "horizontal" ? f.height : f.width) / 2 + p.across * f.half;
  return orientation === "horizontal"
    ? { x: round(main), y: round(cross) }
    : { x: round(cross), y: round(main) };
}

/** A smooth S-curve from a to b, with both control points halfway down the main axis. */
function curve(a: Point, b: Point, orientation: Orientation): string {
  const mid = (a.along + b.along) / 2;
  const pts = [a, { along: mid, across: a.across }, { along: mid, across: b.across }, b].map((p) =>
    project(p, orientation),
  );
  const [p0, c1, c2, p1] = pts;
  return `M${p0.x} ${p0.y} C${c1.x} ${c1.y}, ${c2.x} ${c2.y}, ${p1.x} ${p1.y}`;
}

function link(from: NodeKey, to: Point, leg: number, tone: Tone, rider: boolean, o: Orientation): RoutePath {
  return { leg, tone, rider, d: curve(NODE_SPECS[from], to, o) };
}

function fan(plan: "cautious" | "growth", o: Orientation): RoutePath[] {
  const end = NODE_SPECS[plan === "cautious" ? "pastCautious" : "pastGrowth"];
  return FAN[plan].map((offset) =>
    link(plan, { along: end.along, across: end.across + offset }, 2, plan, offset === 0, o),
  );
}

export function buildRoute(orientation: Orientation): Route {
  const o = orientation;
  const n = NODE_SPECS;
  const paths: RoutePath[] = [
    link("you", n.calc, 0, "ink", true, o),
    link("calc", n.cautious, 1, "cautious", true, o),
    link("calc", n.growth, 1, "growth", true, o),
    ...fan("cautious", o),
    ...fan("growth", o),
    link("pastCautious", n.debate, 3, "cautious", true, o),
    link("pastGrowth", n.debate, 3, "growth", true, o),
    link("debate", n.check, 4, "ink", true, o),
  ];
  const nodes = NODE_KEYS.map((key) => ({
    key,
    ...project(n[key], o),
    leg: n[key].leg,
    tone: n[key].tone,
  }));
  const { width, height } = FRAMES[o];
  return { orientation, width, height, paths, nodes };
}
