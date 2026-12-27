import { formatDay } from "@/lib/format";
import { MARKET_TEXT } from "@/lib/marketText";
import type { ArticleLink, Language } from "@/lib/types";

import styles from "./chat.module.css";

const ARABIC = /\p{Script=Arabic}/u;

interface ArticleLinksProps {
  readonly links: readonly ArticleLink[];
  readonly language: Language;
}

/** Articles quoted by a price answer, under its text in the conversation. */
export function ArticleLinks({ links, language }: ArticleLinksProps) {
  const t = MARKET_TEXT[language];
  return (
    <ul className={styles.articles} aria-label={t.newsTitle} data-title={t.newsTitle}>
      {links.map((link) => (
        <li key={link.url}>
          <a
            href={link.url}
            target="_blank"
            rel="noopener noreferrer"
            dir="auto"
            lang={ARABIC.test(link.title) ? "ar" : undefined}
          >
            {link.title}
          </a>
          <span>
            {link.source}, {formatDay(link.published, language)}{" "}
            <span className={styles.srOnly}>{t.newTab}</span>
          </span>
        </li>
      ))}
    </ul>
  );
}
