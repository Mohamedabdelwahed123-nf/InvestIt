import type { ReactNode } from "react";

import type { UsePast } from "@/hooks/usePast";
import type { Past, PastOutcome } from "@/lib/bourse";
import { formatPercent, formatSignedTnd, formatTnd, shiftDecimal } from "@/lib/format";
import { formatDuration, INVEST_TEXT, type InvestText } from "@/lib/investText";
import type { Language } from "@/lib/types";

import styles from "./invest.module.css";
import { PastStatus } from "./PastStatus";

interface GainSourcesProps {
  /** Null on a site that may not show the exchange: explanations only. */
  readonly past: UsePast | null;
  /** True until the conversation gave the reader's own amount. */
  readonly isExample: boolean;
  readonly language: Language;
}

/** Interest, dividends, price moves and fees, written like the lines of an account statement. */
export function GainSources({ past, isExample, language }: GainSourcesProps) {
  const t = INVEST_TEXT[language];
  const state = past?.state;
  const hasRows = state?.status === "ready" && state.past.rows.length > 0;
  return (
    <section className={styles.section} aria-labelledby="gains-title">
      <div className={styles.head}>
        <h2 id="gains-title">{t.gainsTitle}</h2>
        {hasRows && (
          <p>
            {t.gainsIntro(
              formatTnd(state.request.amount, language),
              formatDuration(state.request.months, language),
            )}{" "}
            {isExample && t.gainsExample}
          </p>
        )}
      </div>
      {past && !hasRows ? (
        <PastStatus past={past} t={t} />
      ) : (
        <Statement past={hasRows ? state.past : null} t={t} language={language} />
      )}
    </section>
  );
}

interface StatementProps {
  readonly past: Past | null;
  readonly t: InvestText;
  readonly language: Language;
}

function gainOf(past: Past, key: "index" | "funds", label: PastOutcome["label"]) {
  return past.rows.find((r) => r.key === key)?.outcomes.find((o) => o.label === label)?.gain;
}

function Statement({ past, t, language }: StatementProps) {
  if (!past) return <Explanations t={t} />;
  const amount = (value: string | undefined, note: string) =>
    value !== undefined && <Amount value={value} note={note} language={language} />;
  const interest = gainOf(past, "funds", "average");
  return (
    <dl className={styles.statement}>
      <Line title={t.interest} text={t.interestText}>
        {amount(interest, t.interestNote) || <small>{t.interestMissing}</small>}
      </Line>
      <Line title={t.dividends} text={t.dividendsText}>
        <small>{t.dividendsNote}</small>
      </Line>
      <Line title={t.price} text={t.priceText}>
        {amount(gainOf(past, "index", "average"), t.priceAverage)}
        {amount(gainOf(past, "index", "bad"), t.priceBad)}
      </Line>
      {past.fees && (
        <Line
          title={t.fees}
          text={t.feesText(formatPercent(shiftDecimal(past.fees.rate, 2), language))}
        >
          {amount(`-${past.fees.total}`, t.feesNote)}
        </Line>
      )}
    </dl>
  );
}

/** The same lines without any figure. */
function Explanations({ t }: { readonly t: InvestText }) {
  return (
    <dl className={styles.statement} data-plain>
      <Line title={t.interest} text={t.interestText} />
      <Line title={t.dividends} text={t.dividendsPlain} />
      <Line title={t.price} text={t.priceText} />
      <Line title={t.fees} text={t.feesPlain} />
    </dl>
  );
}

interface LineProps {
  readonly title: string;
  readonly text: string;
  readonly children?: ReactNode;
}

function Line({ title, text, children }: LineProps) {
  return (
    <div>
      <dt>{title}</dt>
      <dd>{text}</dd>
      {children && <dd className={styles.amounts}>{children}</dd>}
    </div>
  );
}

interface AmountProps {
  readonly value: string;
  readonly note: string;
  readonly language: Language;
}

function Amount({ value, note, language }: AmountProps) {
  return (
    <p data-loss={value.startsWith("-") || undefined}>
      <strong>{formatSignedTnd(value, language)}</strong>
      <small>{note}</small>
    </p>
  );
}
