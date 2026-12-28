import type { IndexCurve } from "@/lib/bourse";
import { toChartNumber } from "@/lib/format";

import styles from "./backdrop.module.css";

const WIDTH = 1000;
const HEIGHT = 500;

/** The curve as an SVG path, first day on the left edge and last day on the right one. */
function linePath({ points }: IndexCurve): string {
  const values = points.map((p) => toChartNumber(p.value));
  const times = points.map((p) => Date.parse(p.day));
  const [low, high] = [Math.min(...values), Math.max(...values)];
  const [start, end] = [times[0], times[times.length - 1]];
  return values
    .map((value, i) => {
      const x = ((times[i] - start) / (end - start || 1)) * WIDTH;
      const y = HEIGHT - ((value - low) / (high - low || 1)) * HEIGHT;
      return `${i ? "L" : "M"}${x.toFixed(1)} ${y.toFixed(1)}`;
    })
    .join("");
}

interface IndexBackdropProps {
  readonly curve: IndexCurve | null;
}

/**
 * The real Tunindex behind the page. It draws itself once, from left to right, by sliding a
 * window over a finished drawing: only transforms move, and nothing runs afterwards.
 */
export function IndexBackdrop({ curve }: IndexBackdropProps) {
  if (!curve) return null;
  const line = linePath(curve);
  return (
    <div className={styles.backdrop} aria-hidden="true" data-testid="index-backdrop">
      <div className={styles.window}>
        <div className={styles.drawing}>
          <svg viewBox={`0 0 ${WIDTH} ${HEIGHT}`} preserveAspectRatio="none">
            <path className={styles.area} d={`${line}V${HEIGHT}H0Z`} />
            <path className={styles.line} d={line} vectorEffect="non-scaling-stroke" />
          </svg>
        </div>
      </div>
    </div>
  );
}
