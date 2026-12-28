import type { Comparison } from "@/lib/bourse";
import type { BourseText } from "@/lib/bourseText";
import { formatTnd, toChartNumber } from "@/lib/format";
import type { Language } from "@/lib/types";

import styles from "./bourse.module.css";

interface VersusProps {
  readonly comparison: Comparison;
  /** Name of the first bar: the share or the portfolio. */
  readonly mine: string;
  readonly t: BourseText;
  readonly language: Language;
}

/** Two bars from zero, so that their lengths compare honestly. */
export function Versus({ comparison, mine, t, language }: VersusProps) {
  const rows = [
    { label: mine, value: comparison.value, kind: "shares" },
    { label: t.inFunds(comparison.fund_count), value: comparison.fund_value, kind: "funds" },
  ];
  const longest = Math.max(...rows.map((r) => toChartNumber(r.value)));
  return (
    <ul className={styles.versus}>
      {rows.map((r) => (
        <li key={r.kind} data-kind={r.kind}>
          <strong>{formatTnd(r.value, language)}</strong> {r.label}
          <svg viewBox="0 0 100 4" preserveAspectRatio="none" aria-hidden="true">
            <rect width={(toChartNumber(r.value) / (longest || 1)) * 100} height="4" />
          </svg>
        </li>
      ))}
    </ul>
  );
}
