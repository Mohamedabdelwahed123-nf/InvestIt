import { formatPercent, formatTnd, toChartNumber } from "@/lib/format";
import { MESSAGES } from "@/lib/i18n";
import { CATEGORY_ORDER, type Allocation, type Language, type Plan } from "@/lib/types";

import styles from "./results.module.css";

interface PlanCardProps {
  readonly plan: Plan;
  readonly language: Language;
}

/** Emergency reserve first, then categories from most stable to riskiest. */
function ordered(allocations: readonly Allocation[]): Allocation[] {
  const rank = (a: Allocation) =>
    (a.purpose === "emergency" ? -1 : 0) * 10 + CATEGORY_ORDER.indexOf(a.category);
  return [...allocations].sort((a, b) => rank(a) - rank(b));
}

export function PlanCard({ plan, language }: PlanCardProps) {
  const t = MESSAGES[language];
  const lines = ordered(plan.allocations).filter((a) => toChartNumber(a.percent) > 0);
  const name = (a: Allocation) =>
    a.purpose === "emergency" ? `${t.categories[a.category]} (${t.emergency})` : t.categories[a.category];

  return (
    <article className={styles.planCard} data-profile={plan.profile} aria-labelledby={`plan-${plan.profile}`}>
      <header className={styles.planHeader}>
        <h3 id={`plan-${plan.profile}`}>{t.profiles[plan.profile]}</h3>
        <p className={styles.planHint}>{t.profileHints[plan.profile]}</p>
        <p className={styles.planTotal}>{formatTnd(plan.amount_tnd, language)}</p>
      </header>

      <div className={styles.allocationBar} role="img" aria-label={t.allocationCaption}>
        {lines.map((a) => (
          <span
            key={`${a.purpose}-${a.category}`}
            className={styles.segment}
            data-category={a.category}
            data-purpose={a.purpose}
            style={{ flexGrow: toChartNumber(a.percent) }}
            title={`${name(a)} · ${formatPercent(a.percent, language)}`}
          />
        ))}
      </div>

      <ul className={styles.allocationList} aria-label={t.allocationCaption}>
        {lines.map((a) => (
          <li key={`${a.purpose}-${a.category}`}>
            <span className={styles.swatch} data-category={a.category} data-purpose={a.purpose} aria-hidden />
            <span className={styles.allocName}>{name(a)}</span>
            <span className={styles.allocPercent}>{formatPercent(a.percent, language)}</span>
            <span className={styles.allocAmount}>{formatTnd(a.amount_tnd, language)}</span>
          </li>
        ))}
      </ul>

      <p className={styles.exposure}>
        {t.equityExposure}
        {language === "fr" ? " : " : ": "}
        <strong>{formatPercent(plan.equity_exposure_percent, language)}</strong>
      </p>
    </article>
  );
}
