"use client";

import { useBourse } from "@/hooks/useBourse";
import { useLanguage } from "@/hooks/useLanguage";
import { BOURSE_FR, type BourseText } from "@/lib/bourseText";
import { BOURSE_EN } from "@/lib/bourseTextEn";
import { formatDay } from "@/lib/format";
import type { Language } from "@/lib/types";

import market from "../market/market.module.css";
import { PrivacyLink } from "../PrivacyLink";
import { SiteHeader } from "../SiteHeader";
import { ExchangeContent } from "./ExchangeContent";
import { Lessons } from "./Lessons";

const TEXT: Readonly<Record<Language, BourseText>> = { fr: BOURSE_FR, en: BOURSE_EN };

interface BourseAppProps {
  readonly apiUrl: string;
  readonly fetchImpl?: typeof fetch;
}

/** The exchange page: the session, every share, a pretend portfolio, alerts and lessons. */
export function BourseApp({ apiUrl, fetchImpl }: BourseAppProps) {
  const [language, setLanguage] = useLanguage();
  const bourse = useBourse(apiUrl, fetchImpl);
  const { state, retry } = bourse;
  const t = TEXT[language];
  const exchange = state.status === "ready" ? state.exchange : null;
  const session = exchange?.session ?? null;

  return (
    <div className={market.shell}>
      <SiteHeader page="bourse" language={language} onLanguage={setLanguage} />
      <main className={market.main}>
        <div className={market.head}>
          <h1>{t.title}</h1>
          <p>{t.intro}</p>
          {exchange && session && (
            <p className={market.updated}>
              {t.session(formatDay(session, language))}. {t.source(exchange.source)}.
            </p>
          )}
          {exchange?.source === "SAMPLE" && <p className={market.sample}>{t.sample}</p>}
        </div>
        {state.status === "loading" && (
          <p className={market.loading} role="status">
            {t.loading}
          </p>
        )}
        {state.status === "error" && (
          <div className={market.failure} role="alert">
            <p>{t.errors[state.code]}</p>
            <button type="button" className={market.button} onClick={retry}>
              {t.retry}
            </button>
          </div>
        )}
        {exchange && !session && <p className={market.empty}>{t.empty}</p>}
        {state.status === "ready" && session && (
          <ExchangeContent
            bourse={bourse}
            ready={state}
            session={session}
            t={t}
            language={language}
          />
        )}
        <Lessons t={t} language={language} />
      </main>
      <footer className={market.footer}>
        <p>{t.footer}</p>
        <PrivacyLink language={language} />
      </footer>
    </div>
  );
}
