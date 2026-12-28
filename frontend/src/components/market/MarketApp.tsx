"use client";

import { useLanguage } from "@/hooks/useLanguage";
import { useMarket } from "@/hooks/useMarket";
import { formatDay } from "@/lib/format";
import { MARKET_TEXT } from "@/lib/marketText";

import { PrivacyLink } from "../PrivacyLink";
import { SiteHeader } from "../SiteHeader";
import styles from "./market.module.css";
import { NewsFront } from "./NewsFront";
import { ProductList } from "./ProductList";
import { SeasonLead } from "./SeasonLead";
import { SuggestForm } from "./SuggestForm";

interface MarketAppProps {
  readonly apiUrl: string;
  readonly fetchImpl?: typeof fetch;
}

/** The prices page: the season and the news first, then every product with its votes. */
export function MarketApp({ apiUrl, fetchImpl }: MarketAppProps) {
  const [language, setLanguage] = useLanguage();
  const { state, retry, vote, suggest } = useMarket(apiUrl, fetchImpl);
  const t = MARKET_TEXT[language];
  const market = state.status === "ready" ? state.market : null;
  const isSample = market?.products.some((p) => p.price?.source === "SAMPLE") ?? false;

  return (
    <div className={styles.shell}>
      <SiteHeader page="prices" language={language} onLanguage={setLanguage} />
      <main className={styles.main}>
        <div className={styles.head}>
          <h1>{t.title}</h1>
          <p>{t.intro}</p>
          {market?.updated && (
            <p className={styles.updated}>{t.updated(formatDay(market.updated, language))}</p>
          )}
          {isSample && <p className={styles.sample}>{t.sample}</p>}
        </div>

        {state.status === "loading" && (
          <p className={styles.loading} role="status">
            {t.loading}
          </p>
        )}
        {state.status === "error" && (
          <div className={styles.failure} role="alert">
            <p>{t.errors[state.code]}</p>
            <button type="button" className={styles.button} onClick={retry}>
              {t.retry}
            </button>
          </div>
        )}
        {state.status === "ready" && (
          <>
            <div className={styles.front}>
              <SeasonLead products={state.market.products} language={language} />
              <NewsFront news={state.news} language={language} />
            </div>
            <ProductList
              market={state.market}
              mine={state.mine}
              language={language}
              onVote={vote}
            />
            <SuggestForm
              categories={state.market.categories}
              language={language}
              onSuggest={suggest}
            />
          </>
        )}
      </main>
      <footer className={styles.footer}>
        <p>{t.footer}</p>
        <PrivacyLink language={language} />
      </footer>
    </div>
  );
}
