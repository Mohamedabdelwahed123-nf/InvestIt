"use client";

import { useEffect } from "react";

import { useChat } from "@/hooks/useChat";
import { useLanguage } from "@/hooks/useLanguage";
import { MESSAGES } from "@/lib/i18n";

import { ChatPanel } from "./ChatPanel";
import styles from "./chat.module.css";
import { Results } from "./Results";
import { RouteStory } from "./RouteStory";

interface InvesitAppProps {
  readonly apiUrl: string;
  readonly fetchImpl?: typeof fetch;
}

export function InvesitApp({ apiUrl, fetchImpl }: InvesitAppProps) {
  const [language, setLanguage] = useLanguage();
  const { state, send, reset } = useChat(apiUrl, fetchImpl);
  const t = MESSAGES[language];

  useEffect(() => {
    document.documentElement.lang = language;
  }, [language]);

  const toggleLanguage = () => setLanguage(language === "fr" ? "en" : "fr");

  return (
    <div className={styles.shell}>
      <header className={styles.topbar}>
        <div className={styles.brand}>
          <h1 className={styles.wordmark}>
            Inves<span>it</span>
          </h1>
          <p className={styles.tagline}>{t.tagline}</p>
        </div>
        <div className={styles.actions}>
          <button type="button" className={styles.ghost} onClick={reset}>
            {t.newConversation}
          </button>
          <button
            type="button"
            className={styles.ghost}
            onClick={toggleLanguage}
            lang={language === "fr" ? "en" : "fr"}
          >
            {t.languageSwitch}
          </button>
        </div>
      </header>

      <p className={styles.banner} role="note">
        {t.banner}
      </p>

      <main className={styles.layout}>
        <ChatPanel state={state} language={language} onSend={(text) => void send(text)} />
        <div className={styles.aside}>
          {state.answer ? (
            <Results answer={state.answer} language={language} />
          ) : (
            <section className={styles.how} aria-labelledby="how-title">
              <h2 id="how-title">{t.howTitle}</h2>
              <ol>
                {t.howSteps.map((step) => (
                  <li key={step}>{step}</li>
                ))}
              </ol>
              <a className={styles.howMore} href="#route">
                {t.howMore} <span aria-hidden="true">↓</span>
              </a>
            </section>
          )}
        </div>
      </main>

      <RouteStory language={language} />
    </div>
  );
}
