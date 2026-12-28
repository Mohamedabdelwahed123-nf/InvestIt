"use client";

import Link from "next/link";
import { useEffect, type ReactNode } from "react";

import { HAS_EXCHANGE } from "@/lib/features";
import { MESSAGES } from "@/lib/i18n";
import type { Language } from "@/lib/types";

import styles from "./chat.module.css";

interface SiteHeaderProps {
  readonly page: "invest" | "prices" | "bourse" | "privacy";
  readonly language: Language;
  readonly onLanguage: (next: Language) => void;
  /** Extra buttons, before the language switch. */
  readonly children?: ReactNode;
}

/** Name, the sections of the site and the language switch, the same on every page. */
export function SiteHeader({ page, language, onLanguage, children }: SiteHeaderProps) {
  const t = MESSAGES[language];
  const other = language === "fr" ? "en" : "fr";
  // The other pages have their own title: only the home page uses the name as its heading.
  const Name = page === "invest" ? "h1" : "p";

  useEffect(() => {
    document.documentElement.lang = language;
  }, [language]);

  return (
    <header className={styles.topbar}>
      <div className={styles.brand}>
        <Name className={styles.wordmark}>
          Inves<span>it</span>
        </Name>
        {page === "invest" && <p className={styles.tagline}>{t.tagline}</p>}
      </div>
      <nav className={styles.nav} aria-label={t.navLabel}>
        <Link href="/" aria-current={page === "invest" ? "page" : undefined}>
          {t.navInvest}
        </Link>
        <Link href="/prix" aria-current={page === "prices" ? "page" : undefined}>
          {t.navPrices}
        </Link>
        {HAS_EXCHANGE && (
          <Link href="/bourse" aria-current={page === "bourse" ? "page" : undefined}>
            {t.navBourse}
          </Link>
        )}
      </nav>
      <div className={styles.actions}>
        {children}
        <button
          type="button"
          className={styles.ghost}
          onClick={() => onLanguage(other)}
          lang={other}
        >
          {t.languageSwitch}
        </button>
      </div>
    </header>
  );
}
