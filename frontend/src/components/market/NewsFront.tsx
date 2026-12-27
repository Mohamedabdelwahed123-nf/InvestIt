"use client";

import { useState } from "react";

import { formatDay } from "@/lib/format";
import type { NewsItem } from "@/lib/market";
import { MARKET_TEXT, NEWS_FILTERS, type NewsFilter } from "@/lib/marketText";
import type { Language } from "@/lib/types";

import { MoveIcon } from "./MoveIcon";
import styles from "./market.module.css";

const PAGE_SIZE = 8;

interface NewsFrontProps {
  readonly news: readonly NewsItem[];
  readonly language: Language;
}

function matches(item: NewsItem, filter: NewsFilter): boolean {
  if (filter === "all") return true;
  return filter === "expected" ? item.expected : item.direction === filter;
}

/** Headlines with their source and date, filtered by what they announce. */
export function NewsFront({ news, language }: NewsFrontProps) {
  const t = MARKET_TEXT[language];
  const [filter, setFilter] = useState<NewsFilter>("all");
  const [shown, setShown] = useState(PAGE_SIZE);
  const items = news.filter((n) => matches(n, filter));

  const choose = (next: NewsFilter) => {
    setFilter(next);
    setShown(PAGE_SIZE);
  };

  return (
    <section className={styles.news} aria-labelledby="news-title">
      <h2 id="news-title">{t.newsTitle}</h2>
      <div className={styles.chips} role="group" aria-label={t.filterLabel}>
        {NEWS_FILTERS.map((f) => (
          <button key={f} type="button" aria-pressed={f === filter} onClick={() => choose(f)}>
            {t.filters[f]} <span>{news.filter((n) => matches(n, f)).length}</span>
          </button>
        ))}
      </div>
      {items.length === 0 ? (
        <p className={styles.empty}>{t.noNews}</p>
      ) : (
        <ul className={styles.headlines}>
          {items.slice(0, shown).map((item) => (
            <Headline key={item.url} item={item} language={language} />
          ))}
        </ul>
      )}
      {items.length > shown && (
        <button
          type="button"
          className={styles.button}
          onClick={() => setShown((n) => n + PAGE_SIZE)}
        >
          {t.more}
        </button>
      )}
    </section>
  );
}

function Headline({ item, language }: { readonly item: NewsItem; readonly language: Language }) {
  const t = MARKET_TEXT[language];
  return (
    <li>
      <p className={styles.meta}>
        <span className={styles.tag} data-move={item.direction}>
          <MoveIcon move={item.direction} />
          {t.tags[item.direction]}
          {item.expected && `, ${t.expectedTag}`}
        </span>
        <span>
          {item.source},{" "}
          <time dateTime={item.published}>{formatDay(item.published, language)}</time>
        </span>
      </p>
      <a
        href={item.url}
        target="_blank"
        rel="noopener noreferrer"
        lang={item.language}
        dir={item.language === "ar" ? "rtl" : "ltr"}
      >
        {item.title}
        <span className={styles.srOnly}> {t.newTab}</span>
      </a>
    </li>
  );
}
