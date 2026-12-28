"use client";

import { useState, type FormEvent } from "react";

import type { Alert, AlertResult, Stock } from "@/lib/bourse";
import type { BourseText } from "@/lib/bourseText";
import { formatDay, formatTnd } from "@/lib/format";
import type { Language } from "@/lib/types";
import { MAX_ALERTS } from "@/lib/wallet";

import market from "../market/market.module.css";
import styles from "./bourse.module.css";

const PRICE = /^\d{1,6}([.,]\d{1,3})?$/;
const ZERO = /^0+([.,]0+)?$/;

type SetAlerts = (alerts: readonly Alert[]) => Promise<boolean>;

interface AlertFormProps {
  readonly stock: Stock;
  readonly session: string;
  readonly alerts: readonly Alert[];
  readonly t: BourseText;
  readonly onAlerts: SetAlerts;
}

export function AlertForm({ stock, session, alerts, t, onAlerts }: AlertFormProps) {
  const [side, setSide] = useState<Alert["side"]>("below");
  const [price, setPrice] = useState("");
  const [problem, setProblem] = useState("");
  const [isBusy, setIsBusy] = useState(false);

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault();
    const typed = price.trim();
    if (!PRICE.test(typed) || ZERO.test(typed)) return setProblem(t.badPrice);
    if (alerts.length >= MAX_ALERTS) return setProblem(t.tooMany);
    const alert = { ticker: stock.ticker, side, price: typed.replace(",", "."), since: session };
    setIsBusy(true);
    const isSaved = await onAlerts([...alerts, alert]);
    setIsBusy(false);
    setProblem(isSaved ? "" : t.errors.refused);
    if (isSaved) setPrice("");
  };

  return (
    <form className={styles.order} onSubmit={(e) => void onSubmit(e)} noValidate>
      <h4>{t.alertTitle}</h4>
      <div className={market.chips} role="group" aria-label={t.alertTitle}>
        {(["below", "above"] as const).map((s) => (
          <button key={s} type="button" aria-pressed={side === s} onClick={() => setSide(s)}>
            {t[s]}
          </button>
        ))}
      </div>
      <label className={market.field}>
        {t.alertPrice}
        <input
          inputMode="decimal"
          autoComplete="off"
          value={price}
          aria-invalid={problem !== ""}
          aria-describedby="alert-status"
          onChange={(e) => {
            setPrice(e.target.value);
            setProblem("");
          }}
        />
      </label>
      <button type="submit" className={market.button} disabled={isBusy}>
        {t.alertAdd}
      </button>
      <p id="alert-status" role="status" className={problem ? market.fieldError : styles.quiet}>
        {problem || t.alertIntro}
      </p>
    </form>
  );
}

interface AlertListProps {
  readonly alerts: readonly Alert[];
  readonly results: readonly AlertResult[];
  readonly names: ReadonlyMap<string, string>;
  readonly t: BourseText;
  readonly language: Language;
  readonly onAlerts: SetAlerts;
}

/** Every alert of this browser, the reached ones marked. */
export function AlertList({ alerts, results, names, t, language, onAlerts }: AlertListProps) {
  if (alerts.length === 0) return null;
  return (
    <section className={styles.alerts} aria-labelledby="alerts-title">
      <h2 id="alerts-title">{t.alertsTitle}</h2>
      <ul>
        {alerts.map((alert, i) => {
          const reached = results[i]?.reached ?? null;
          const name = names.get(alert.ticker) ?? alert.ticker;
          const label = `${name} : ${t[alert.side].toLowerCase()} ${formatTnd(alert.price, language)}`;
          return (
            <li key={`${alert.ticker}-${alert.side}-${alert.price}-${i}`} data-reached={!!reached}>
              <span>{label}</span>
              <strong>
                {reached
                  ? t.reached(formatTnd(reached.value, language), formatDay(reached.day, language))
                  : t.waiting}
              </strong>
              <button
                type="button"
                className={market.button}
                aria-label={`${t.remove} : ${label}`}
                onClick={() => void onAlerts(alerts.filter((_, at) => at !== i))}
              >
                {t.remove}
              </button>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
