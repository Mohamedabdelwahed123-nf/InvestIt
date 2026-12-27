"use client";

import { useState, type FormEvent } from "react";

import type { MarketCategory } from "@/lib/market";
import { MARKET_TEXT } from "@/lib/marketText";
import type { Language } from "@/lib/types";

import styles from "./market.module.css";

const MAX_NAME = 60;
/** Same rule as the server: letters, digits and simple punctuation. */
const NAME = /^[\p{L}\p{M}\p{N}_' ,.()%/-]{2,60}$/u;

type Status = "idle" | "invalid" | "sending" | "failed" | "done";

interface SuggestFormProps {
  readonly categories: readonly MarketCategory[];
  readonly language: Language;
  readonly onSuggest: (name: string, category: string) => Promise<boolean>;
}

export function SuggestForm({ categories, language, onSuggest }: SuggestFormProps) {
  const t = MARKET_TEXT[language];
  const [name, setName] = useState("");
  const [category, setCategory] = useState(categories[0]?.id ?? "");
  const [status, setStatus] = useState<Status>("idle");
  const problem = { invalid: t.suggestInvalid, failed: t.errors.refused }[status as string];

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault();
    const clean = name.trim().replaceAll("’", "'");
    if (!NAME.test(clean)) {
      setStatus("invalid");
      return;
    }
    setStatus("sending");
    const isSaved = await onSuggest(clean, category);
    setStatus(isSaved ? "done" : "failed");
    if (isSaved) setName("");
  };

  return (
    <section className={styles.suggest} aria-labelledby="suggest-title">
      <div>
        <h2 id="suggest-title">{t.suggestTitle}</h2>
        <p>{t.suggestIntro}</p>
      </div>
      <form onSubmit={(e) => void onSubmit(e)} noValidate>
        <label className={styles.field}>
          {t.suggestName}
          <input
            value={name}
            maxLength={MAX_NAME}
            aria-invalid={status === "invalid"}
            aria-describedby="suggest-status"
            onChange={(e) => {
              setName(e.target.value);
              setStatus("idle");
            }}
          />
        </label>
        <label className={styles.field}>
          {t.suggestCategory}
          <select value={category} onChange={(e) => setCategory(e.target.value)}>
            {categories.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name[language]}
              </option>
            ))}
          </select>
        </label>
        <button type="submit" className={styles.primary} disabled={status === "sending"}>
          {status === "sending" ? t.suggestSending : t.suggestSend}
        </button>
        <p id="suggest-status" className={problem ? styles.fieldError : styles.done} role="status">
          {problem ?? (status === "done" ? t.suggestDone : "")}
        </p>
      </form>
    </section>
  );
}
