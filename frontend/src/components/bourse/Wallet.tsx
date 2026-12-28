"use client";

import { useState } from "react";

import type { Portfolio } from "@/lib/bourse";
import type { BourseText } from "@/lib/bourseText";
import { formatDay, formatTnd } from "@/lib/format";
import type { Language } from "@/lib/types";

import market from "../market/market.module.css";
import styles from "./bourse.module.css";
import { Trend } from "./Trend";
import { Versus } from "./Versus";

interface WalletProps {
  /** Null when the saved orders could not be computed. */
  readonly portfolio: Portfolio | null;
  readonly startCash: string;
  readonly names: ReadonlyMap<string, string>;
  /** Day of the last very large move of each share. */
  readonly jumps: ReadonlyMap<string, string | null>;
  readonly t: BourseText;
  readonly language: Language;
  readonly onReset: () => Promise<void>;
}

function Reset({ t, onReset }: Pick<WalletProps, "t" | "onReset">) {
  const [isAsking, setIsAsking] = useState(false);
  if (!isAsking) {
    return (
      <button type="button" className={market.button} onClick={() => setIsAsking(true)}>
        {t.reset}
      </button>
    );
  }
  return (
    <div className={styles.actions} role="group" aria-label={t.resetSure}>
      <p>{t.resetSure}</p>
      <button
        type="button"
        className={market.button}
        onClick={() => void onReset().then(() => setIsAsking(false))}
      >
        {t.resetYes}
      </button>
      <button type="button" className={market.button} onClick={() => setIsAsking(false)}>
        {t.cancel}
      </button>
    </div>
  );
}

type ContentProps = Omit<WalletProps, "portfolio" | "onReset"> & { readonly portfolio: Portfolio };

function Content({ portfolio, startCash, names, jumps, t, language }: ContentProps) {
  const money = (value: string) => formatTnd(value, language);
  const day = (value: string) => formatDay(value, language);
  const { comparison, positions, trades } = portfolio;
  const totals = [
    [t.cash, portfolio.cash],
    [t.feesPaid, portfolio.fees],
    [t.gain, portfolio.gain],
  ] as const;
  /** Warning about a held share that jumped after the first order on it. */
  const warning = (ticker: string) => {
    const jump = jumps.get(ticker);
    if (!jump || !trades.some((o) => o.ticker === ticker && o.day < jump)) return null;
    return <p className={styles.jump}>{t.jump(day(jump))}</p>;
  };
  return (
    <>
      <dl className={styles.totals}>
        <div>
          <dt>{t.worth}</dt>
          <dd>
            {money(portfolio.value)} <Trend rate={portfolio.gain_rate} language={language} />
          </dd>
        </div>
        {totals.map(([label, value]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd>{money(value)}</dd>
          </div>
        ))}
      </dl>
      <ul className={styles.positions}>
        {positions.map((p) => (
          <li key={p.ticker}>
            <h3>
              {p.quantity} × {names.get(p.ticker) ?? p.ticker}
            </h3>
            <p>
              {t.averageCost} : {money(p.average_cost)}
            </p>
            <p>
              {t.value} : {money(p.value)} <Trend rate={p.gain_rate} language={language} />
            </p>
            {warning(p.ticker)}
          </li>
        ))}
      </ul>
      <div className={styles.whatIf}>
        <h3>{t.versus}</h3>
        {comparison ? (
          <>
            <p>{t.versusText(money(startCash), day(comparison.start), day(comparison.end))}</p>
            <Versus comparison={comparison} mine={t.mine} t={t} language={language} />
          </>
        ) : (
          <p>{t.versusSoon}</p>
        )}
      </div>
      <details className={styles.trades}>
        <summary>{t.ordersTitle(trades.length)}</summary>
        <ol>
          {trades.map((o, i) => (
            <li key={i}>
              {day(o.day)} : {t[o.side].toLowerCase()} {o.quantity} ×{" "}
              {names.get(o.ticker) ?? o.ticker}, {money(o.price)} ({t.feesPaid.toLowerCase()} :{" "}
              {money(o.fee)})
            </li>
          ))}
        </ol>
      </details>
    </>
  );
}

export function Wallet({ portfolio, onReset, ...rest }: WalletProps) {
  const { t, startCash, language } = rest;
  const isEmpty = portfolio?.trades.length === 0;
  return (
    <section className={styles.wallet} aria-labelledby="wallet-title">
      <h2 id="wallet-title">{t.walletTitle}</h2>
      {portfolio === null && <p role="alert">{t.walletBroken}</p>}
      {isEmpty && <p>{t.walletEmpty(formatTnd(startCash, language))}</p>}
      {portfolio && !isEmpty && <Content portfolio={portfolio} {...rest} />}
      {!isEmpty && <Reset t={t} onReset={onReset} />}
    </section>
  );
}
