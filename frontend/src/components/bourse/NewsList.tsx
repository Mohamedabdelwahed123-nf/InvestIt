import type { CompanyNews } from "@/lib/bourse";
import { formatDay } from "@/lib/format";
import { MARKET_TEXT } from "@/lib/marketText";
import type { Language } from "@/lib/types";

import market from "../market/market.module.css";

interface NewsListProps {
  readonly news: readonly CompanyNews[];
  readonly language: Language;
}

export function NewsList({ news, language }: NewsListProps) {
  return (
    <ul className={market.headlines}>
      {news.map((n) => (
        <li key={n.url}>
          <a href={n.url} target="_blank" rel="noopener noreferrer" lang="fr">
            {n.title}
            <span className={market.srOnly}> {MARKET_TEXT[language].newTab}</span>
          </a>
          <p className={market.meta}>
            <span>{n.source}</span>
            <span>{formatDay(n.published, language)}</span>
          </p>
        </li>
      ))}
    </ul>
  );
}
