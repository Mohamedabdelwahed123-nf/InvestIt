"use client";

import { useRef, useState } from "react";

import type { ReadyBourse, UseBourse } from "@/hooks/useBourse";
import type { BourseText } from "@/lib/bourseText";
import type { Language } from "@/lib/types";

import market from "../market/market.module.css";
import { AlertForm, AlertList } from "./Alerts";
import styles from "./bourse.module.css";
import { IndexFront } from "./IndexFront";
import { NewsList } from "./NewsList";
import { OrderForm } from "./OrderForm";
import { StockList } from "./StockList";
import { StockPanel } from "./StockPanel";
import { Wallet } from "./Wallet";

interface ExchangeContentProps {
  readonly bourse: UseBourse;
  readonly ready: ReadyBourse;
  /** Latest trading day: pretend orders are executed at its closing prices. */
  readonly session: string;
  readonly t: BourseText;
  readonly language: Language;
}

export function ExchangeContent({ bourse, ready, session, t, language }: ExchangeContentProps) {
  const { exchange, news, orders, portfolio, alerts, results } = ready;
  const { client, keepOrders, reset, setAlerts } = bourse;
  const [ticker, setTicker] = useState<string | null>(null);
  const panel = useRef<HTMLElement>(null);
  const names = new Map(exchange.stocks.map((s) => [s.ticker, s.name]));
  const jumps = new Map(exchange.stocks.map((s) => [s.ticker, s.jump_day]));
  const stock =
    exchange.stocks.find((s) => s.ticker === ticker) ??
    exchange.stocks.find((s) => s.day === session); // first in the alphabet, traded that day
  const shared = { t, language };

  const pick = (next: string) => {
    setTicker(next);
    panel.current?.focus();
  };

  return (
    <>
      <AlertList {...shared} alerts={alerts} results={results} names={names} onAlerts={setAlerts} />
      <IndexFront {...shared} exchange={exchange} onPick={pick} />
      <section className={styles.shares} aria-labelledby="shares-title">
        <h2 id="shares-title">{t.sharesTitle}</h2>
        <StockList
          {...shared}
          stocks={exchange.stocks}
          session={session}
          picked={stock?.ticker ?? null}
          onPick={pick}
        />
        {stock && (
          <section ref={panel} tabIndex={-1} className={styles.panel} aria-labelledby="share-name">
            <h3 id="share-name">{stock.name}</h3>
            {/* The key gives each share its own fresh data and forms. */}
            <StockPanel
              {...shared}
              key={`panel-${stock.ticker}`}
              client={client}
              ticker={stock.ticker}
              source={exchange.source}
            />
            <div className={styles.forms} key={`forms-${stock.ticker}`}>
              <OrderForm
                {...shared}
                client={client}
                stock={stock}
                session={session}
                feeRate={exchange.fee_rate}
                orders={orders}
                onKeep={keepOrders}
              />
              <AlertForm
                stock={stock}
                session={session}
                alerts={alerts}
                t={t}
                onAlerts={setAlerts}
              />
            </div>
          </section>
        )}
      </section>
      <Wallet
        {...shared}
        portfolio={portfolio}
        startCash={exchange.start_cash}
        names={names}
        jumps={jumps}
        onReset={reset}
      />
      <section className={market.news} aria-labelledby="company-news">
        <h2 id="company-news">{t.newsTitle}</h2>
        {news.length === 0 ? <p>{t.noNews}</p> : <NewsList news={news} language={language} />}
      </section>
    </>
  );
}
