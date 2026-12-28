"use client";

import { useState, type PointerEvent } from "react";

import type { Point } from "@/lib/bourse";
import { formatDay, toChartNumber } from "@/lib/format";
import type { Language } from "@/lib/types";

import styles from "./bourse.module.css";

const WIDTH = 640;
const HEIGHT = 220;
const PAD = 8;

interface LineChartProps {
  readonly points: readonly Point[];
  /** Says in words what the line shows. */
  readonly label: string;
  readonly format: (value: string) => string;
  readonly language: Language;
}

/** Closing prices over time. The day under the pointer, or the last one, is written above. */
export function LineChart({ points, label, format, language }: LineChartProps) {
  const [picked, setPicked] = useState<number | null>(null);
  if (points.length < 2) return null;
  const values = points.map((p) => toChartNumber(p.value));
  const times = points.map((p) => Date.parse(p.day));
  const [low, high] = [Math.min(...values), Math.max(...values)];
  const [start, end] = [times[0], times[times.length - 1]];
  const spots = values.map((value, i) => ({
    x: PAD + ((times[i] - start) / (end - start || 1)) * (WIDTH - 2 * PAD),
    y: HEIGHT - PAD - ((value - low) / (high - low || 1)) * (HEIGHT - 2 * PAD),
  }));
  const shown = Math.min(picked ?? points.length - 1, points.length - 1);

  const onMove = (event: PointerEvent<SVGSVGElement>) => {
    const box = event.currentTarget.getBoundingClientRect();
    const x = ((event.clientX - box.left) / (box.width || 1)) * WIDTH;
    const distances = spots.map((s) => Math.abs(s.x - x));
    setPicked(distances.indexOf(Math.min(...distances)));
  };

  return (
    <figure className={styles.chart}>
      <figcaption>
        <strong>{format(points[shown].value)}</strong> {formatDay(points[shown].day, language)}
      </figcaption>
      <svg
        viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
        role="img"
        aria-label={label}
        onPointerMove={onMove}
        onPointerLeave={() => setPicked(null)}
      >
        <polyline
          points={spots.map(({ x, y }) => `${x.toFixed(1)},${y.toFixed(1)}`).join(" ")}
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinejoin="round"
          vectorEffect="non-scaling-stroke"
        />
        {picked !== null && (
          <line x1={spots[shown].x} x2={spots[shown].x} y1={0} y2={HEIGHT} className={styles.guide} />
        )}
        <circle cx={spots[shown].x} cy={spots[shown].y} r="5" fill="currentColor" />
      </svg>
      <p aria-hidden="true">
        <span>{formatDay(points[0].day, language)}</span>
        <span>{formatDay(points[points.length - 1].day, language)}</span>
      </p>
    </figure>
  );
}
