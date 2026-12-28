import { INVEST_TEXT } from "@/lib/investText";
import { START_STEPS } from "@/lib/startSteps";
import type { Language } from "@/lib/types";

import styles from "./invest.module.css";

interface StartStepsProps {
  readonly language: Language;
}

/** The path to a real account in Tunisia, in order, each step with its official source. */
export function StartSteps({ language }: StartStepsProps) {
  const t = INVEST_TEXT[language];
  return (
    <section className={styles.section} aria-labelledby="start-title">
      <div className={styles.head}>
        <h2 id="start-title">{t.stepsTitle}</h2>
        <p>{t.stepsIntro}</p>
      </div>
      <ol className={styles.steps}>
        {START_STEPS[language].map((step) => (
          <li key={step.title}>
            <h3>{step.title}</h3>
            <p>{step.text}</p>
            <ul>
              {step.sources.map((s) => (
                <li key={s.url}>
                  <a href={s.url} target="_blank" rel="noreferrer">
                    {s.label}
                  </a>
                </li>
              ))}
            </ul>
          </li>
        ))}
      </ol>
    </section>
  );
}
