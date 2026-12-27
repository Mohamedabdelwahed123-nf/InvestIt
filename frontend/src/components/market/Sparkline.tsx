import { formatPeriod, formatTnd, toChartNumber } from "@/lib/format";
import type { PricePoint } from "@/lib/market";
import { MARKET_TEXT } from "@/lib/marketText";
import type { Language } from "@/lib/types";

import styles from "./market.module.css";

const WIDTH = 96;
const HEIGHT = 28;
const PAD = 3;
const MONTHS_PER_YEAR = 12;

/** Month number since year 0, so that a month without a report leaves a real gap in time. */
function monthIndex(period: string): number {
  const [year, month] = period.split("-").map(Number);
  return year * MONTHS_PER_YEAR + month;
}

interface SparklineProps {
  readonly points: readonly PricePoint[];
  readonly language: Language;
}

/** Shape of the monthly price over the published history; exact values are in the label. */
export function Sparkline({ points, language }: SparklineProps) {
  if (points.length < 2) return null;
  const sorted = points.toSorted((a, b) => a.period.localeCompare(b.period));
  const values = sorted.map((p) => toChartNumber(p.price_tnd));
  const [low, high] = [Math.min(...values), Math.max(...values)];
  const start = monthIndex(sorted[0].period);
  const span = monthIndex(sorted[sorted.length - 1].period) - start || 1;
  const spots = sorted.map((p, i) => ({
    x: PAD + ((monthIndex(p.period) - start) / span) * (WIDTH - 2 * PAD),
    y: HEIGHT - PAD - ((values[i] - low) / (high - low || 1)) * (HEIGHT - 2 * PAD),
  }));
  const last = spots[spots.length - 1];
  const label = MARKET_TEXT[language].history(
    formatPeriod(sorted[0].period, language),
    formatPeriod(sorted[sorted.length - 1].period, language),
    formatTnd(sorted[values.indexOf(low)].price_tnd, language),
    formatTnd(sorted[values.indexOf(high)].price_tnd, language),
  );

  return (
    <svg className={styles.spark} viewBox={`0 0 ${WIDTH} ${HEIGHT}`} role="img" aria-label={label}>
      <title>{label}</title>
      <polyline
        points={spots.map(({ x, y }) => `${x.toFixed(1)},${y.toFixed(1)}`).join(" ")}
        fill="none"
        stroke="var(--ink-2)"
        strokeWidth="1.5"
        strokeLinejoin="round"
      />
      <circle cx={last.x} cy={last.y} r="2.5" fill="var(--ink)" />
    </svg>
  );
}
