import type { Exchange, Point, Stock } from "@/lib/bourse";
import type { BourseText } from "@/lib/bourseText";
import { formatDay, formatNumber, toChartNumber } from "@/lib/format";
import type { Language } from "@/lib/types";

import styles from "./bourse.module.css";
import { LineChart } from "./LineChart";
import { Trend } from "./Trend";

/** What a line chart shows, in one sentence. */
export function describe(
  t: BourseText,
  name: string,
  points: readonly Point[],
  format: (value: string) => string,
  language: Language,
): string {
  if (points.length === 0) return name;
  const sorted = points.toSorted((a, b) => toChartNumber(a.value) - toChartNumber(b.value));
  return t.chart(
    name,
    formatDay(points[0].day, language),
    formatDay(points[points.length - 1].day, language),
    format(sorted[0].value),
    format(sorted[sorted.length - 1].value),
  );
}

interface MoversProps {
  readonly title: string;
  readonly empty: string;
  readonly stocks: readonly Stock[];
  readonly language: Language;
  readonly onPick: (ticker: string) => void;
}

function Movers({ title, empty, stocks, language, onPick }: MoversProps) {
  return (
    <section>
      <h3>{title}</h3>
      {stocks.length === 0 && <p>{empty}</p>}
      <ul>
        {stocks.map((s) => (
          <li key={s.ticker}>
            <button type="button" onClick={() => onPick(s.ticker)}>
              {s.name}
            </button>
            <Trend rate={s.change_rate} language={language} />
          </li>
        ))}
      </ul>
    </section>
  );
}

interface IndexFrontProps {
  readonly exchange: Exchange;
  readonly t: BourseText;
  readonly language: Language;
  readonly onPick: (ticker: string) => void;
}

/** The session at a glance: the index over a year, then the largest moves of the day. */
export function IndexFront({ exchange, t, language, onPick }: IndexFrontProps) {
  const { index } = exchange;
  const byTicker = new Map(exchange.stocks.map((s) => [s.ticker, s]));
  const pick = (tickers: readonly string[]) => tickers.flatMap((k) => byTicker.get(k) ?? []);
  const format = (value: string) => formatNumber(value, language);
  if (!index) return null;

  return (
    <div className={styles.front}>
      <section className={styles.index} aria-labelledby="index-title">
        <h2 id="index-title">{t.indexTitle}</h2>
        <p className={styles.year}>
          <strong>
            <Trend rate={index.year_change_rate} language={language} />
          </strong>{" "}
          {t.overYear}
        </p>
        <p>
          <Trend rate={index.change_rate} language={language} /> {t.sinceLast}
        </p>
        <LineChart
          points={index.history}
          label={describe(t, "Tunindex", index.history, format, language)}
          format={format}
          language={language}
        />
      </section>
      <div className={styles.movers}>
        <Movers
          title={t.up}
          empty={t.noMove}
          stocks={pick(exchange.up)}
          language={language}
          onPick={onPick}
        />
        <Movers
          title={t.down}
          empty={t.noMove}
          stocks={pick(exchange.down)}
          language={language}
          onPick={onPick}
        />
        <p>{t.moveNote}</p>
      </div>
    </div>
  );
}
