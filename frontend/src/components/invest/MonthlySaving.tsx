"use client";

import { useState } from "react";

import { usePast } from "@/hooks/usePast";
import type { Past, PastKey } from "@/lib/bourse";
import type { BourseClient } from "@/lib/bourseClient";
import { formatDay, formatTnd } from "@/lib/format";
import { formatDuration, INVEST_TEXT, type InvestText } from "@/lib/investText";
import type { Language } from "@/lib/types";

import styles from "./invest.module.css";
import { gainRange, OutcomeBars } from "./OutcomeBars";
import { PastStatus } from "./PastStatus";

const DURATIONS = [12, 24, 36, 60, 96] as const;
const FIRST_AMOUNT = "100";
const MAX_AMOUNT = 100_000;
const AMOUNT = /^\d{1,6}(\.\d{1,3})?$/;
const ORDER: readonly PastKey[] = ["funds", "index_common", "index"];

const isAmount = (v: string) => AMOUNT.test(v) && Number(v) >= 1 && Number(v) <= MAX_AMOUNT;

interface MonthlySavingProps {
  readonly client: BourseClient;
  readonly language: Language;
}

/** The same payment every month, replayed on the past of bond funds and of the exchange. */
export function MonthlySaving({ client, language }: MonthlySavingProps) {
  const t = INVEST_TEXT[language];
  const [amount, setAmount] = useState(FIRST_AMOUNT);
  const [months, setMonths] = useState<number>(DURATIONS[0]);
  const isValid = isAmount(amount);
  const past = usePast(client, isValid ? { amount, months, every_month: true } : null);
  const { state, isUpdating } = past;

  return (
    <section className={styles.section} aria-labelledby="monthly-title">
      <div className={styles.head}>
        <h2 id="monthly-title">{t.monthlyTitle}</h2>
        <p>{t.monthlyIntro}</p>
      </div>
      <div className={styles.simulator}>
        <form className={styles.controls} onSubmit={(e) => e.preventDefault()}>
          <label>
            {t.monthlyAmount}
            <input
              type="number"
              inputMode="decimal"
              min={1}
              max={MAX_AMOUNT}
              step="any"
              value={amount}
              aria-invalid={!isValid}
              aria-describedby={isValid ? undefined : "monthly-problem"}
              onChange={(e) => setAmount(e.target.value)}
            />
          </label>
          {!isValid && (
            <p id="monthly-problem" className={styles.problem}>
              {t.monthlyBad}
            </p>
          )}
          <fieldset>
            <legend>{t.monthlyDuration}</legend>
            <div>
              {DURATIONS.map((d) => (
                <label key={d}>
                  <input
                    type="radio"
                    name="monthly-duration"
                    checked={d === months}
                    onChange={() => setMonths(d)}
                  />
                  <span>{formatDuration(d, language)}</span>
                </label>
              ))}
            </div>
          </fieldset>
        </form>
        {isValid && (
          <div className={styles.answer} aria-busy={isUpdating}>
            {state.status === "ready" && state.past.rows.length > 0 ? (
              <MonthlyResult past={state.past} t={t} language={language} />
            ) : (
              <PastStatus past={past} t={t} />
            )}
          </div>
        )}
      </div>
    </section>
  );
}

interface MonthlyResultProps {
  readonly past: Past;
  readonly t: InvestText;
  readonly language: Language;
}

function MonthlyResult({ past, t, language }: MonthlyResultProps) {
  const rows = ORDER.flatMap((key) => past.rows.filter((r) => r.key === key));
  const range = gainRange(rows.flatMap((r) => [r.worst, ...r.outcomes]));
  const day = (iso: string) => formatDay(iso, language);
  return (
    <>
      <p className={styles.paid}>
        {t.paid} <strong>{formatTnd(past.paid_in ?? "0", language)}</strong>
      </p>
      <div className={styles.compared}>
        {rows.map((r) => (
          <section key={r.key} aria-label={t.rows[r.key]}>
            <h3>{t.rows[r.key]}</h3>
            <p className={styles.quiet}>{t.period(day(r.start), day(r.end))}</p>
            <OutcomeBars
              outcomes={[r.worst, ...r.outcomes]}
              range={range}
              tone={r.key === "funds" ? "funds" : "index"}
              t={t}
              language={language}
            />
            <p className={styles.quiet}>{t.overlap(r.separate_count)}</p>
          </section>
        ))}
      </div>
      <p className={styles.quiet}>
        {rows.length > 1 ? t.commonNote : t.onlyIndex} {t.monthlyNote}
      </p>
    </>
  );
}
