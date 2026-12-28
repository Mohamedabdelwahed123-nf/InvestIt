import type { PastOutcome } from "@/lib/bourse";
import { formatRate, formatTnd, toChartNumber } from "@/lib/format";
import type { InvestText } from "@/lib/investText";
import type { Language } from "@/lib/types";

import styles from "./invest.module.css";

/** Lowest and highest gain of several results, zero included: one ruler for all their bars. */
export function gainRange(outcomes: readonly PastOutcome[]): readonly [number, number] {
  const gains = outcomes.map((o) => toChartNumber(o.gain));
  return [Math.min(0, ...gains), Math.max(0, ...gains)];
}

interface OutcomeBarsProps {
  readonly outcomes: readonly PastOutcome[];
  readonly range: readonly [number, number];
  readonly tone: "index" | "funds";
  readonly t: InvestText;
  readonly language: Language;
}

/** One line per result: a loss grows to the left of the amount paid, a gain to the right. */
export function OutcomeBars({ outcomes, range, tone, t, language }: OutcomeBarsProps) {
  const [low, high] = range;
  const x = (gain: number) => ((gain - low) / (high - low || 1)) * 100;
  const zero = x(0);
  return (
    <ul className={styles.bars} data-tone={tone}>
      {outcomes.map((o) => {
        const gain = toChartNumber(o.gain);
        return (
          <li key={o.label} data-loss={gain < 0 || undefined}>
            <span>{t.outcomes[o.label]}</span>
            <strong>{formatTnd(o.final_value, language)}</strong>
            <em>{formatRate(o.return_rate, language)}</em>
            <svg viewBox="0 0 100 10" preserveAspectRatio="none" aria-hidden="true">
              <rect x={Math.min(zero, x(gain))} width={Math.abs(x(gain) - zero)} height="10" />
              <line x1={zero} x2={zero} y1="-2" y2="12" vectorEffect="non-scaling-stroke" />
            </svg>
          </li>
        );
      })}
    </ul>
  );
}
