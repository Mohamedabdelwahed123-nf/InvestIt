"use client";

import { useMemo, useRef } from "react";

import { useMediaQuery } from "@/hooks/useMediaQuery";
import { useRouteDrawing } from "@/hooks/useRouteDrawing";
import { MESSAGES, type RouteText } from "@/lib/i18n";
import { LEG_COUNT, buildRoute, type Route, type RouteNode } from "@/lib/route";
import type { Language } from "@/lib/types";

import styles from "./route.module.css";

interface RouteStoryProps {
  readonly language: Language;
}

/**
 * "From your message to two plans": a pinned stage where scrolling draws the path a request
 * takes, from the saver's answers through the no-AI calculator, the fork into two plans, the
 * test on past data and the agents' debate, to the final check. Fully drawn and readable without
 * JavaScript and under reduced motion.
 */
export function RouteStory({ language }: RouteStoryProps) {
  const t = MESSAGES[language].route;
  const isNarrow = useMediaQuery("(max-width: 720px)");
  const isReduced = useMediaQuery("(prefers-reduced-motion: reduce)");
  const route = useMemo(() => buildRoute(isNarrow ? "vertical" : "horizontal"), [isNarrow]);
  const sectionRef = useRef<HTMLElement>(null);
  useRouteDrawing(sectionRef, route, isReduced);

  return (
    <section id="route" ref={sectionRef} className={styles.stage} aria-labelledby="route-title">
      <div className={styles.pin}>
        <header className={styles.head}>
          <p className={styles.eyebrow}>{t.eyebrow}</p>
          <h2 id="route-title">{t.title}</h2>
          <p className={styles.intro}>{t.intro}</p>
        </header>
        <p className={styles.readout} aria-hidden="true">
          {t.step} <span data-readout="">01</span> / {String(LEG_COUNT).padStart(2, "0")}
        </p>
        <RouteDiagram route={route} text={t} />
        <ol className={styles.rail}>
          {t.steps.map((step, i) => (
            <li key={step.title} data-step={i}>
              <span className={styles.stepNumber} aria-hidden="true">
                {String(i + 1).padStart(2, "0")}
              </span>
              <h3>{step.title}</h3>
              <p>{step.body}</p>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}

interface RouteDiagramProps {
  readonly route: Route;
  readonly text: RouteText;
}

function RouteDiagram({ route, text }: RouteDiagramProps) {
  const lines = route.paths.map((path, i) => ({ ...path, i }));
  return (
    <div className={styles.diagram}>
      <svg viewBox={`0 0 ${route.width} ${route.height}`} role="img" aria-label={text.diagram}>
        <g className={styles.ghost}>
          {lines.map((p) => (
            <path key={p.i} d={p.d} />
          ))}
        </g>
        <g className={styles.legs}>
          {lines.map((p) => (
            <path
              key={p.i}
              d={p.d}
              pathLength={1}
              data-leg={p.leg}
              data-tone={p.tone}
              data-fan={p.leg === 2 && !p.rider ? "" : undefined}
            />
          ))}
        </g>
        {route.nodes.map((node) => (
          <Node key={node.key} node={node} label={text.nodes[node.key]} route={route} />
        ))}
        {lines
          .filter((p) => p.rider)
          .map((p) => (
            <g key={p.i} className={styles.rider} data-rider={p.i} data-tone={p.tone}>
              <circle r={12} />
              <circle r={4.5} />
            </g>
          ))}
      </svg>
    </div>
  );
}

/** Extra clearance for labels next to a fan of outcome lines (the growth fan is wider). */
const FAN_CLEARANCE: Partial<Record<RouteNode["key"], number>> = { pastCautious: 18, pastGrowth: 42 };

function labelPlacement(node: RouteNode, route: Route) {
  const extra = FAN_CLEARANCE[node.key] ?? 0;
  const centre = route.orientation === "horizontal" ? route.height / 2 : route.width / 2;
  const offset = route.orientation === "horizontal" ? node.y - centre : node.x - centre;
  if (route.orientation === "horizontal") {
    // Below the lower branch, except beside a fan of outcome lines: always above those.
    const dy = offset > 0 && extra === 0 ? 34 : -(22 + extra);
    return { x: node.x, y: node.y + dy, anchor: "middle" as const };
  }
  if (offset === 0) return { x: node.x + 18, y: node.y + 5, anchor: "start" as const };
  // Branch labels sit on the outer side, away from the other branch.
  const dx = 16 + extra * 0.75;
  return offset < 0
    ? { x: node.x - dx, y: node.y + 6, anchor: "end" as const }
    : { x: node.x + dx, y: node.y + 6, anchor: "start" as const };
}

interface NodeProps {
  readonly node: RouteNode;
  readonly label: string;
  readonly route: Route;
}

function Node({ node, label, route }: NodeProps) {
  const place = labelPlacement(node, route);
  const isEnd = node.key === "check";
  return (
    <g className={styles.node} data-node-leg={node.leg} data-tone={node.tone}>
      <circle cx={node.x} cy={node.y} r={isEnd ? 11 : 7} />
      {isEnd && <path className={styles.tick} d={`M${node.x - 5} ${node.y} l3.5 3.5 l6.5 -7`} />}
      <text x={place.x} y={place.y} textAnchor={place.anchor}>
        {label}
      </text>
    </g>
  );
}
