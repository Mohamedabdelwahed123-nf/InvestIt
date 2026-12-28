"use client";

import { useState, type FormEvent } from "react";

import type { Order, Portfolio, Side, Stock, Trade } from "@/lib/bourse";
import type { BourseClient } from "@/lib/bourseClient";
import type { BourseText } from "@/lib/bourseText";
import { formatRate, formatTnd } from "@/lib/format";
import type { Language } from "@/lib/types";
import { MAX_ORDERS } from "@/lib/wallet";

import market from "../market/market.module.css";
import styles from "./bourse.module.css";

const WHOLE = /^[1-9]\d{0,6}$/;
const MAX_QUANTITY = 1_000_000;
const SIDES: readonly Side[] = ["buy", "sell"];

interface Quote {
  readonly orders: readonly Order[];
  readonly portfolio: Portfolio;
  readonly trade: Trade;
}

interface OrderFormProps {
  readonly client: BourseClient;
  readonly stock: Stock;
  readonly session: string;
  readonly feeRate: string;
  readonly orders: readonly Order[];
  readonly t: BourseText;
  readonly language: Language;
  readonly onKeep: (orders: readonly Order[], portfolio: Portfolio) => void;
}

/** Two steps: the server first computes the exact cost with its fees, then the user confirms. */
export function OrderForm(props: OrderFormProps) {
  const { client, stock, session, feeRate, orders, t, language, onKeep } = props;
  const [side, setSide] = useState<Side>("buy");
  const [quantity, setQuantity] = useState("");
  const [quote, setQuote] = useState<Quote | null>(null);
  const [isBusy, setIsBusy] = useState(false);
  const [message, setMessage] = useState<{ text: string; isError: boolean } | null>(null);

  const change = (update: () => void) => {
    update();
    setQuote(null);
    setMessage(null);
  };
  const refuse = (text: string) => setMessage({ text, isError: true });

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault();
    const count = quantity.trim();
    if (!WHOLE.test(count) || Number(count) > MAX_QUANTITY) return refuse(t.badQuantity);
    if (orders.length >= MAX_ORDERS) return refuse(t.tooMany);
    const order: Order = { ticker: stock.ticker, side, quantity: Number(count), day: session };
    const next = [...orders, order];
    setIsBusy(true);
    const result = await client.portfolio(next);
    setIsBusy(false);
    if (!result.ok) return refuse(t.refusals[result.reason ?? ""] ?? t.errors[result.code]);
    const trade = result.data.trades.at(-1);
    if (!trade) return refuse(t.errors.bad_response);
    setMessage(null);
    setQuote({ orders: next, portfolio: result.data, trade });
  };

  const confirm = () => {
    if (!quote) return;
    onKeep(quote.orders, quote.portfolio);
    setQuote(null);
    setQuantity("");
    setMessage({ text: t.orderDone, isError: false });
  };

  return (
    <form className={styles.order} onSubmit={(e) => void onSubmit(e)} noValidate>
      <h4>{t.orderTitle}</h4>
      <div className={market.chips} role="group" aria-label={t.orderTitle}>
        {SIDES.map((s) => (
          <button
            key={s}
            type="button"
            aria-pressed={side === s}
            disabled={isBusy}
            onClick={() => change(() => setSide(s))}
          >
            {t[s]}
          </button>
        ))}
      </div>
      <label className={market.field}>
        {t.quantity}
        <input
          inputMode="numeric"
          autoComplete="off"
          value={quantity}
          disabled={isBusy}
          aria-invalid={message?.isError ?? false}
          aria-describedby="order-status"
          onChange={(e) => change(() => setQuantity(e.target.value))}
        />
      </label>
      {quote ? (
        <>
          <dl>
            <dt>{t.price}</dt>
            <dd>{formatTnd(quote.trade.price, language)}</dd>
            <dt>{t.fee(formatRate(feeRate, language).replace("+", ""))}</dt>
            <dd>{formatTnd(quote.trade.fee, language)}</dd>
            <dt>{side === "buy" ? t.totalBuy : t.totalSell}</dt>
            <dd>
              <strong>{formatTnd(quote.trade.total, language)}</strong>
            </dd>
            <dt>{t.cashAfter}</dt>
            <dd>{formatTnd(quote.portfolio.cash, language)}</dd>
          </dl>
          <div className={styles.actions}>
            <button type="button" className={market.primary} onClick={confirm}>
              {t.confirm}
            </button>
            <button type="button" className={market.button} onClick={() => setQuote(null)}>
              {t.cancel}
            </button>
          </div>
        </>
      ) : (
        <button type="submit" className={market.primary} disabled={isBusy}>
          {isBusy ? t.computing : t.estimate}
        </button>
      )}
      <p
        id="order-status"
        role="status"
        className={message?.isError ? market.fieldError : market.done}
      >
        {message?.text}
      </p>
    </form>
  );
}
