import type { UsePast } from "@/hooks/usePast";
import type { InvestText } from "@/lib/investText";

import styles from "./invest.module.css";

interface PastStatusProps {
  readonly past: UsePast;
  readonly t: InvestText;
}

/** What to say while there is no result: loading, an error with a retry, or the reason why. */
export function PastStatus({ past, t }: PastStatusProps) {
  const { state, retry } = past;
  if (state.status === "loading") {
    return (
      <p className={styles.quiet} aria-live="polite">
        {t.loading}
      </p>
    );
  }
  if (state.status === "error") {
    return (
      <div className={styles.problem}>
        <p>{t.errors[state.code]}</p>
        <button type="button" onClick={retry}>
          {t.retry}
        </button>
      </div>
    );
  }
  return state.past.reason && <p className={styles.problem}>{t.reasons[state.past.reason]}</p>;
}
