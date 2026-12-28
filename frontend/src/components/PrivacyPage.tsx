"use client";

import { useLanguage } from "@/hooks/useLanguage";
import { AI, CONTACT, OWNER } from "@/lib/features";
import { PRIVACY_TEXT, type PrivacyText } from "@/lib/privacyText";

import styles from "./page.module.css";
import { SiteHeader } from "./SiteHeader";

function aiSentence(t: PrivacyText): string {
  if (AI === "off") return t.aiOff;
  return AI === "local" ? t.aiLocal : t.aiOutside(AI);
}

/** What the site keeps about its visitors, in plain words. */
export function PrivacyPage() {
  const [language, setLanguage] = useLanguage();
  const t = PRIVACY_TEXT[language];
  return (
    <>
      <SiteHeader page="privacy" language={language} onLanguage={setLanguage} />
      <main className={styles.page}>
        <h1>{t.title}</h1>
        <p className={styles.intro}>{t.intro}</p>
        <div className={styles.sections}>
          {[...t.sections, { title: t.aiTitle, body: aiSentence(t) }].map((s) => (
            <section key={s.title}>
              <h2>{s.title}</h2>
              <p>{s.body}</p>
            </section>
          ))}
          {(OWNER || CONTACT) && (
            <section>
              <h2>{t.ownerTitle}</h2>
              <p>
                {OWNER && t.owner(OWNER)}{" "}
                {CONTACT && (
                  <>
                    {t.contact} <a href={`mailto:${CONTACT}`}>{CONTACT}</a>
                  </>
                )}
              </p>
            </section>
          )}
        </div>
      </main>
    </>
  );
}
