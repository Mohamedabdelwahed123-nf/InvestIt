import { formatMonth, formatSignedPercent } from "@/lib/format";
import { seasonal, type Product, type Season } from "@/lib/market";
import { MARKET_TEXT } from "@/lib/marketText";
import type { Language } from "@/lib/types";

import styles from "./market.module.css";

interface SeasonLeadProps {
  readonly products: readonly Product[];
  readonly language: Language;
}

/** What usually rises or falls at this time of year, from the past years' published prices. */
export function SeasonLead({ products, language }: SeasonLeadProps) {
  const t = MARKET_TEXT[language];
  const moves = seasonal(products);
  if (moves.length === 0) return null;
  const title = (s: Season) =>
    (s.direction === "up" ? t.seasonUp : t.seasonDown)(
      formatMonth(s.from_month, language),
      formatMonth(s.to_month, language),
    );
  const groups = [
    moves.filter((p) => p.season.direction === "up"),
    moves.filter((p) => p.season.direction === "down"),
  ].filter((group) => group.length > 0);

  return (
    <div className={styles.season}>
      {groups.map((group) => {
        const { season } = group[0];
        const id = `season-${season.direction}`;
        return (
          <section key={id} aria-labelledby={id}>
            <h2 id={id}>{title(season)}</h2>
            <ul>
              {group.map((p) => (
                <li key={p.id}>
                  <span>{p.name[language]}</span>
                  <strong>{formatSignedPercent(p.season.median_percent, language)}</strong>
                </li>
              ))}
            </ul>
          </section>
        );
      })}
      <p className={styles.note}>{t.seasonNote(Math.min(...moves.map((p) => p.season.years)))}</p>
    </div>
  );
}
