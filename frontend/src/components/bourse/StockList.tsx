"use client";

import { useState } from "react";

import type { Stock } from "@/lib/bourse";
import type { BourseText } from "@/lib/bourseText";
import { formatDay, formatTnd } from "@/lib/format";
import { searchKey } from "@/lib/market";
import type { Language } from "@/lib/types";

import market from "../market/market.module.css";
import styles from "./bourse.module.css";
import { Trend } from "./Trend";

interface StockListProps {
  readonly stocks: readonly Stock[];
  readonly session: string;
  readonly picked: string | null;
  readonly t: BourseText;
  readonly language: Language;
  readonly onPick: (ticker: string) => void;
}

export function StockList({ stocks, session, picked, t, language, onPick }: StockListProps) {
  const [search, setSearch] = useState("");
  const key = searchKey(search);
  const found = stocks.filter((s) => searchKey(`${s.name} ${s.ticker}`).includes(key));

  return (
    <div className={styles.list}>
      <label className={market.field}>
        {t.search}
        <input type="search" value={search} onChange={(e) => setSearch(e.target.value)} />
      </label>
      {found.length === 0 && <p>{t.noShare}</p>}
      <div className={styles.scroll} tabIndex={0} role="region" aria-label={t.sharesTitle}>
        <table>
          <thead>
            <tr>
              <th scope="col">{t.share}</th>
              <th scope="col">{t.close}</th>
              <th scope="col">{t.dayMove}</th>
              <th scope="col">{t.yearMove}</th>
            </tr>
          </thead>
          <tbody>
            {found.map((s) => (
              <tr key={s.ticker} data-picked={s.ticker === picked}>
                <th scope="row">
                  <button
                    type="button"
                    aria-pressed={s.ticker === picked}
                    onClick={() => onPick(s.ticker)}
                  >
                    {s.name}
                  </button>
                  {s.day !== session && <small>{t.lastTrade(formatDay(s.day, language))}</small>}
                </th>
                <td>{formatTnd(s.close, language)}</td>
                <td>
                  <Trend rate={s.day === session ? s.change_rate : null} language={language} />
                </td>
                <td>
                  <Trend rate={s.year_change_rate} language={language} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
