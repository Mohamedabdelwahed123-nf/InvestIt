"use client";

import { useMemo } from "react";

import { useChat } from "@/hooks/useChat";
import { useIndexCurve } from "@/hooks/useIndexCurve";
import { useLanguage } from "@/hooks/useLanguage";
import { usePast } from "@/hooks/usePast";
import type { IndexCurve } from "@/lib/bourse";
import { BourseClient } from "@/lib/bourseClient";
import { AI, HAS_EXCHANGE } from "@/lib/features";
import { formatDay } from "@/lib/format";
import { MESSAGES } from "@/lib/i18n";
import { INVEST_TEXT } from "@/lib/investText";
import type { AnswerPayload, Language } from "@/lib/types";

import { ChatPanel } from "./ChatPanel";
import styles from "./chat.module.css";
import { ExchangeBlock } from "./invest/ExchangeBlock";
import { GainSources } from "./invest/GainSources";
import { IndexBackdrop } from "./invest/IndexBackdrop";
import invest from "./invest/invest.module.css";
import { MonthlySaving } from "./invest/MonthlySaving";
import { StartSteps } from "./invest/StartSteps";
import { PrivacyLink } from "./PrivacyLink";
import { Results } from "./Results";
import { RouteStory } from "./RouteStory";
import { SiteHeader } from "./SiteHeader";

const HAS_AI = AI !== "off";
const EXAMPLE = { amount: "1000", months: 12, every_month: false } as const;

interface InvesitAppProps {
  readonly apiUrl: string;
  readonly fetchImpl?: typeof fetch;
  /** Calls about the exchange, separate from the conversation. */
  readonly dataFetch?: typeof fetch;
}

/** The amount and duration of the reader's plans, or the example before the conversation. */
function requestOf(answer: AnswerPayload | null) {
  const plan = answer?.plans?.cautious;
  return plan ? { ...EXAMPLE, amount: plan.amount_tnd, months: plan.months } : EXAMPLE;
}

export function InvesitApp({ apiUrl, fetchImpl, dataFetch }: InvesitAppProps) {
  const [language, setLanguage] = useLanguage();
  const { state, send, reset } = useChat(apiUrl, fetchImpl);
  const client = useMemo(() => new BourseClient(apiUrl, dataFetch), [apiUrl, dataFetch]);
  const curve = useIndexCurve(HAS_EXCHANGE ? client : null);
  const past = usePast(client, HAS_EXCHANGE ? requestOf(state.answer) : null);
  const t = MESSAGES[language];

  return (
    <div className={styles.shell}>
      <IndexBackdrop curve={curve} />
      <SiteHeader page="invest" language={language} onLanguage={setLanguage}>
        {state.entries.length > 0 && (
          <button type="button" className={styles.ghost} onClick={reset}>
            {t.newConversation}
          </button>
        )}
      </SiteHeader>

      <p className={styles.banner} role="note">
        {t.banner}
      </p>

      <main>
        <div className={styles.layout}>
          <ChatPanel state={state} language={language} onSend={(text) => void send(text)} />
          <div className={styles.aside}>
            {state.answer ? (
              <Results
                answer={state.answer}
                language={language}
                exchange={HAS_EXCHANGE && <ExchangeBlock past={past} language={language} />}
              />
            ) : (
              <HowItWorks language={language} />
            )}
          </div>
        </div>
        <div className={invest.learn}>
          <GainSources
            past={HAS_EXCHANGE ? past : null}
            isExample={!state.answer?.plans}
            language={language}
          />
          {HAS_EXCHANGE && <MonthlySaving client={client} language={language} />}
          <StartSteps language={language} />
        </div>
        {HAS_AI && <RouteStory language={language} />}
      </main>
      <Footer curve={curve} language={language} />
    </div>
  );
}

function HowItWorks({ language }: { readonly language: Language }) {
  const t = MESSAGES[language];
  return (
    <section className={styles.how} aria-labelledby="how-title">
      <h2 id="how-title">{t.howTitle}</h2>
      <ol>
        {(HAS_AI ? t.howSteps : [...t.howSteps.slice(0, 2), t.howCheck]).map((step) => (
          <li key={step}>{step}</li>
        ))}
      </ol>
      {HAS_AI && (
        <a className={styles.howMore} href="#route">
          {t.howMore} <span aria-hidden="true">↓</span>
        </a>
      )}
    </section>
  );
}

interface FooterProps {
  readonly curve: IndexCurve | null;
  readonly language: Language;
}

function Footer({ curve, language }: FooterProps) {
  const t = INVEST_TEXT[language];
  const days = curve?.points.map((p) => formatDay(p.day, language)) ?? [];
  const legend =
    curve?.source === "SAMPLE" ? t.backdropSample : t.backdrop(days[0], days[days.length - 1]);
  return (
    <footer className={invest.footer}>
      {curve && <p>{legend}</p>}
      <p>{t.footer}</p>
      <PrivacyLink language={language} />
    </footer>
  );
}
