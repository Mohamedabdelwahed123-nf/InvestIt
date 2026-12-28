import { formatRate } from "@/lib/format";
import type { Language } from "@/lib/types";

import styles from "./bourse.module.css";

interface TrendProps {
  /** A fraction ("0.05" = 5%), or null when there is nothing to compare with. */
  readonly rate: string | null;
  readonly language: Language;
}

/** A change with its sign and colour; the sign alone is enough to read it. */
export function Trend({ rate, language }: TrendProps) {
  if (rate === null) return <span className={styles.trend}>–</span>;
  const sign = Math.sign(Number(rate)); // direction only, never displayed
  return (
    <span className={styles.trend} data-trend={sign > 0 ? "up" : sign < 0 ? "down" : "flat"}>
      {formatRate(rate, language)}
    </span>
  );
}
