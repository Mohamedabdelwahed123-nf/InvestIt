"use client";

/**
 * Bad / average / good outcomes of both plans on one value axis (a range-dot chart).
 *
 * One row per plan: a 2px line from the bad (p10) to the good (p90) final value, a larger dot at
 * the average (p50), and a dashed reference line at the starting amount. Every value shown is a
 * formatted calculator string; floats are used only for positions. A table view follows.
 */

import { useState } from "react";

import { formatRate, formatTnd, toChartNumber } from "@/lib/format";
import { MESSAGES } from "@/lib/i18n";
import { PROFILES, type Language, type Outcome, type Profile, type Simulation } from "@/lib/types";

import styles from "./results.module.css";

interface OutcomeChartProps {
  readonly simulations: Readonly<Partial<Record<Profile, Simulation>>>;
  readonly startAmount: string;
  readonly language: Language;
}

interface Hovered {
  readonly profile: Profile;
  readonly outcome: Outcome;
}

// A narrow viewBox keeps the SVG text readable when the chart shrinks to a phone's width.
const WIDTH = 520;
const ROW = 64;
const TOP = 34;
const SIDE = 24;
const LABEL_W = 96; // left column for the plan names, clear of the plot
const PAD_RATIO = 0.06;

function domain(rows: readonly Simulation[], start: number): [number, number] {
  const values = rows.flatMap((s) => s.outcomes.map((o) => toChartNumber(o.final_value_tnd)));
  const lo = Math.min(start, ...values);
  const hi = Math.max(start, ...values);
  const pad = (hi - lo || 1) * PAD_RATIO;
  return [lo - pad, hi + pad];
}

export function OutcomeChart({ simulations, startAmount, language }: OutcomeChartProps) {
  const t = MESSAGES[language];
  const [hovered, setHovered] = useState<Hovered | null>(null);
  const rows = PROFILES.flatMap((p) => (simulations[p] ? [simulations[p]] : []));
  const start = toChartNumber(startAmount);
  const [lo, hi] = domain(rows, start);
  const x = (v: number) => LABEL_W + SIDE + ((v - lo) / (hi - lo)) * (WIDTH - LABEL_W - 2 * SIDE);
  const height = TOP + rows.length * ROW + 8;
  const byLabel = (s: Simulation, label: Outcome["label"]) => s.outcomes.find((o) => o.label === label);

  return (
    <figure className={styles.chartFigure}>
      <ul className={styles.legend} aria-label={t.plan}>
        {rows.map((s) => (
          <li key={s.profile}>
            <span className={styles.legendDot} data-profile={s.profile} aria-hidden />
            {t.profiles[s.profile]}
          </li>
        ))}
        <li>
          <span className={styles.legendStart} aria-hidden />
          {t.startAmount}
        </li>
      </ul>

      <div className={styles.chartWrap}>
        <svg
          viewBox={`0 0 ${WIDTH} ${height}`}
          className={styles.chart}
          // "group", not "img": an img role hides the focusable outcome marks from screen readers.
          role="group"
          aria-label={t.outcomesTitle}
          onMouseLeave={() => setHovered(null)}
        >
          <line x1={x(start)} x2={x(start)} y1={TOP - 14} y2={height - 4} className={styles.startLine} />
          <text x={x(start)} y={TOP - 20} textAnchor="middle" className={styles.axisText}>
            {formatTnd(startAmount, language)}
          </text>
          {rows.map((s, i) => {
            const y = TOP + i * ROW + ROW / 2;
            const bad = byLabel(s, "bad");
            const good = byLabel(s, "good");
            return (
              <g key={s.profile} data-profile={s.profile} className={styles.series}>
                <text x={0} y={y + 4} className={styles.rowLabel}>
                  {t.profiles[s.profile]}
                </text>
                {bad && good && (
                  <line
                    x1={x(toChartNumber(bad.final_value_tnd))}
                    x2={x(toChartNumber(good.final_value_tnd))}
                    y1={y}
                    y2={y}
                    className={styles.rangeLine}
                  />
                )}
                {s.outcomes.map((o) => {
                  const cx = x(toChartNumber(o.final_value_tnd));
                  const isAverage = o.label === "average";
                  return (
                    <g key={o.label}>
                      <circle
                        cx={cx}
                        cy={y}
                        r={isAverage ? 7 : 5}
                        className={isAverage ? styles.dotAverage : styles.dot}
                      />
                      {isAverage && (
                        <text x={cx} y={y + 24} textAnchor="middle" className={styles.valueText}>
                          {formatTnd(o.final_value_tnd, language)}
                        </text>
                      )}
                      <circle
                        cx={cx}
                        cy={y}
                        r={14}
                        className={styles.hit}
                        tabIndex={0}
                        aria-label={`${t.profiles[s.profile]}, ${t.outcomeLabels[o.label]} : ${formatTnd(o.final_value_tnd, language)}`}
                        onMouseEnter={() => setHovered({ profile: s.profile, outcome: o })}
                        onFocus={() => setHovered({ profile: s.profile, outcome: o })}
                        onBlur={() => setHovered(null)}
                      />
                    </g>
                  );
                })}
              </g>
            );
          })}
        </svg>
        {hovered && (
          <div
            className={styles.tooltip}
            role="status"
            style={{ left: `${(x(toChartNumber(hovered.outcome.final_value_tnd)) / WIDTH) * 100}%` }}
          >
            <strong>
              {t.profiles[hovered.profile]} · {t.outcomeLabels[hovered.outcome.label]}
            </strong>
            <span>{formatTnd(hovered.outcome.final_value_tnd, language)}</span>
            <span>
              {t.gain} {formatTnd(hovered.outcome.gain_tnd, language)} ({formatRate(hovered.outcome.return_rate, language)})
            </span>
          </div>
        )}
      </div>

      <OutcomeTable rows={rows} language={language} />
    </figure>
  );
}

interface OutcomeTableProps {
  readonly rows: readonly Simulation[];
  readonly language: Language;
}

function OutcomeTable({ rows, language }: OutcomeTableProps) {
  const t = MESSAGES[language];
  return (
    <div className={styles.tableWrap}>
      <table className={styles.table}>
        <caption>{t.tableCaption}</caption>
        <thead>
          <tr>
            <th scope="col">{t.plan}</th>
            <th scope="col">{t.outcomeLabels.bad}</th>
            <th scope="col">{t.outcomeLabels.average}</th>
            <th scope="col">{t.outcomeLabels.good}</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((s) => (
            <tr key={s.profile}>
              <th scope="row">{t.profiles[s.profile]}</th>
              {(["bad", "average", "good"] as const).map((label) => {
                const o = s.outcomes.find((item) => item.label === label);
                return (
                  <td key={label}>
                    {o ? (
                      <>
                        {formatTnd(o.final_value_tnd, language)}
                        <span className={styles.tableRate}>{formatRate(o.return_rate, language)}</span>
                      </>
                    ) : (
                      "—"
                    )}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
