import type { UsePast } from "@/hooks/usePast";
import type { Past, PastRow } from "@/lib/bourse";
import { formatDay, formatNumber, formatRate, formatTnd } from "@/lib/format";
import { formatDuration, INVEST_TEXT, type InvestText } from "@/lib/investText";
import type { Language } from "@/lib/types";

import styles from "./invest.module.css";
import { gainRange, OutcomeBars } from "./OutcomeBars";
import { PastStatus } from "./PastStatus";

interface ExchangeBlockProps {
  readonly past: UsePast;
  readonly language: Language;
}

/** The reader's amount in the real exchange, beside the two plans and never mixed into them. */
export function ExchangeBlock({ past, language }: ExchangeBlockProps) {
  const t = INVEST_TEXT[language];
  const { state } = past;
  const row = state.status === "ready" && state.past.rows.find((r) => r.key === "index");
  return (
    <article className={styles.block} aria-labelledby="exchange-title">
      <header>
        <h3 id="exchange-title">{t.blockTitle}</h3>
        <p>{t.blockHint}</p>
      </header>
      {state.status === "ready" && row ? (
        <>
          <div className={styles.blockResult}>
            <p>
              {t.blockIntro(
                formatTnd(state.request.amount, language),
                formatDuration(state.request.months, language),
              )}
            </p>
            <OutcomeBars
              outcomes={[row.worst, ...row.outcomes]}
              range={gainRange([row.worst, ...row.outcomes])}
              tone="index"
              t={t}
              language={language}
            />
          </div>
          <Risks past={state.past} row={row} t={t} language={language} />
        </>
      ) : (
        <PastStatus past={past} t={t} />
      )}
    </article>
  );
}

interface RisksProps {
  readonly past: Past;
  readonly row: PastRow;
  readonly t: InvestText;
  readonly language: Language;
}

function Risks({ past, row, t, language }: RisksProps) {
  const day = (iso: string) => formatDay(iso, language);
  const count = (n: number) => formatNumber(String(n), language);
  const { fall } = past;
  return (
    <div className={styles.risks}>
      <p>
        <strong>{t.losing(count(row.losing_count), count(row.window_count))}</strong>{" "}
        {t.overlap(row.separate_count)}
      </p>
      {fall && (
        <p>
          <strong>{t.fall(formatRate(fall.rate, language), day(fall.peak), day(fall.low))}</strong>{" "}
          {fall.recovered ? t.recovered(day(fall.recovered)) : t.notRecovered}
        </p>
      )}
      <p className={styles.quiet}>{t.basis(day(row.start), day(row.end))}</p>
    </div>
  );
}
