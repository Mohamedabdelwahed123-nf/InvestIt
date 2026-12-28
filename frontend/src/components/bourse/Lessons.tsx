import type { BourseText } from "@/lib/bourseText";
import { LESSONS } from "@/lib/lessons";
import type { Language } from "@/lib/types";

import styles from "./bourse.module.css";

export function Lessons({ t, language }: { readonly t: BourseText; readonly language: Language }) {
  return (
    <section className={styles.lessons} aria-labelledby="lessons-title">
      <h2 id="lessons-title">{t.lessonsTitle}</h2>
      <div>
        {LESSONS[language].map(({ title, text, source }) => (
          <article key={title}>
            <h3>{title}</h3>
            <p>{text}</p>
            {source && (
              <a href={source.url} target="_blank" rel="noopener noreferrer">
                {source.label}
              </a>
            )}
          </article>
        ))}
      </div>
    </section>
  );
}
