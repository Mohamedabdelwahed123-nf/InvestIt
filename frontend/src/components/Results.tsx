import { MESSAGES } from "@/lib/i18n";
import { PROFILES, type AnswerPayload, type Language } from "@/lib/types";

import { OutcomeChart } from "./OutcomeChart";
import { PlanCard } from "./PlanCard";
import styles from "./results.module.css";

interface ResultsProps {
  readonly answer: AnswerPayload;
  readonly language: Language;
}

/** The two plans, the past outcomes, the sources and, always last, the disclaimer. */
export function Results({ answer, language }: ResultsProps) {
  const t = MESSAGES[language];
  const plans = answer.plans;
  const isSample = answer.data_sources.includes("SAMPLE");
  const hasSimulations = !!answer.simulations && Object.keys(answer.simulations).length > 0;

  return (
    <section className={styles.results} aria-labelledby="results-title">
      <div className={styles.resultsHead}>
        <h2 id="results-title">{t.resultsTitle}</h2>
        {isSample && (
          <p className={styles.sample}>
            <span className={styles.sampleBadge}>{t.sampleBadge}</span>
            {t.sampleExplain}
          </p>
        )}
      </div>

      {plans && (
        <div className={styles.planGrid}>
          {PROFILES.map((p) => (
            <PlanCard key={p} plan={plans[p]} language={language} />
          ))}
        </div>
      )}

      <section className={styles.outcomes} aria-labelledby="outcomes-title">
        <h3 id="outcomes-title">{t.outcomesTitle}</h3>
        {hasSimulations && answer.simulations && plans ? (
          <>
            <OutcomesIntro answer={answer} language={language} />
            <OutcomeChart
              simulations={answer.simulations}
              startAmount={plans.cautious.amount_tnd}
              language={language}
            />
          </>
        ) : (
          <p className={styles.notice} role="note">
            {t.noSimulation}
          </p>
        )}
      </section>

      {answer.sources.length > 0 && (
        <section aria-labelledby="sources-title" className={styles.sources}>
          <h3 id="sources-title">{t.sourcesTitle}</h3>
          <ul>
            {answer.sources.map((s, i) => (
              <li key={`${s.document}-${s.page}-${i}`}>
                {s.document}, {t.page} {s.page}
              </li>
            ))}
          </ul>
        </section>
      )}

      <p className={styles.disclaimer} data-testid="disclaimer">
        {answer.disclaimer}
      </p>
    </section>
  );
}

function OutcomesIntro({ answer, language }: ResultsProps) {
  const first = PROFILES.map((p) => answer.simulations?.[p]).find((s) => s !== undefined);
  if (!first) return null;
  const t = MESSAGES[language];
  return (
    <p className={styles.outcomesIntro}>
      {t.outcomesIntro(first.window_count, first.months, first.first_window_end, first.last_window_end)}
    </p>
  );
}
