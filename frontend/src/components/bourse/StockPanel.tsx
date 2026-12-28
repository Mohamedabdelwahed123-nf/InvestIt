"use client";

import { useEffect, useState } from "react";

import type { StockDetail } from "@/lib/bourse";
import type { BourseClient } from "@/lib/bourseClient";
import type { BourseText } from "@/lib/bourseText";
import { formatDay, formatRate, formatTnd } from "@/lib/format";
import type { Loaded } from "@/lib/request";
import type { Language } from "@/lib/types";

import styles from "./bourse.module.css";
import { describe } from "./IndexFront";
import { LineChart } from "./LineChart";
import { NewsList } from "./NewsList";
import { Versus } from "./Versus";

interface StockPanelProps {
  readonly client: BourseClient;
  readonly ticker: string;
  readonly source: string;
  readonly t: BourseText;
  readonly language: Language;
}

/** One share: its year, its worst fall, the bond-fund alternative and its headlines. */
export function StockPanel({ client, ticker, source, t, language }: StockPanelProps) {
  const [loaded, setLoaded] = useState<Loaded<StockDetail> | null>(null);

  useEffect(() => {
    let isCurrent = true;
    void client.stock(ticker).then((result) => {
      if (isCurrent) setLoaded(result);
    });
    return () => {
      isCurrent = false;
    };
  }, [client, ticker]);

  if (!loaded) return <p role="status">{t.loading}</p>;
  if (!loaded.ok) return <p role="alert">{t.errors[loaded.code]}</p>;
  const { stock, history, low, high, worst_fall_rate, comparison, news, url } = loaded.data;
  const format = (value: string) => formatTnd(value, language);

  return (
    <div className={styles.detail}>
      <LineChart
        points={history}
        label={describe(t, stock.name, history, format, language)}
        format={format}
        language={language}
      />
      <dl className={styles.facts}>
        <div>
          <dt>{t.range}</dt>
          <dd>
            {format(low)} – {format(high)}
          </dd>
        </div>
        <div>
          <dt>{t.worstFall}</dt>
          <dd>{formatRate(worst_fall_rate, language)}</dd>
        </div>
      </dl>
      {stock.jump_day && (
        <p className={styles.jump}>{t.jump(formatDay(stock.jump_day, language))}</p>
      )}
      {comparison && (
        <div className={styles.whatIf}>
          <p>{t.whatIf(format(comparison.amount), formatDay(comparison.start, language))}</p>
          <Versus comparison={comparison} mine={t.inShares} t={t} language={language} />
          <p className={styles.quiet}>{t.whatIfNote}</p>
        </div>
      )}
      {news.length > 0 && <NewsList news={news} language={language} />}
      <a href={url} target="_blank" rel="noopener noreferrer">
        {t.page(source)}
      </a>
    </div>
  );
}
