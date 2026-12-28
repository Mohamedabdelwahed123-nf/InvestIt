"use client";

import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";

import type { ChatState } from "@/hooks/useChat";
import { useIsReady } from "@/hooks/useIsReady";
import { useMediaQuery } from "@/hooks/useMediaQuery";
import { MESSAGES } from "@/lib/i18n";
import type { Language } from "@/lib/types";

import { ArticleLinks } from "./ArticleLinks";
import styles from "./chat.module.css";

const MAX_CHARS = 2000;

interface ChatPanelProps {
  readonly state: ChatState;
  readonly language: Language;
  readonly onSend: (text: string) => void;
}

export function ChatPanel({ state, language, onSend }: ChatPanelProps) {
  const t = MESSAGES[language];
  const [draft, setDraft] = useState("");
  const logRef = useRef<HTMLOListElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const refocusAfterTurn = useRef(false);
  const isReady = useIsReady();
  const isTouch = useMediaQuery("(pointer: coarse)");
  const hasPlans = !!state.answer?.plans;

  // Keep the newest message in view inside the scrollable conversation.
  useEffect(() => {
    const log = logRef.current;
    if (log) log.scrollTop = log.scrollHeight;
  }, [state.entries.length]);

  // The textarea is disabled during a turn, which drops keyboard focus: give it back after.
  useEffect(() => {
    if (state.busy || !refocusAfterTurn.current) return;
    refocusAfterTurn.current = false;
    // On a phone, focus opens the keyboard over the plans that just arrived.
    if (hasPlans && isTouch) return;
    inputRef.current?.focus();
  }, [state.busy, hasPlans, isTouch]);

  const submit = (text: string) => {
    if (!text.trim() || state.busy) return;
    refocusAfterTurn.current = true;
    onSend(text);
    setDraft("");
  };

  const onSubmit = (event: FormEvent) => {
    event.preventDefault();
    submit(draft);
  };

  const onKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      submit(draft);
    }
  };

  return (
    <section className={styles.panel} aria-labelledby="chat-title">
      <h2 id="chat-title" className={styles.srOnly}>
        {t.chatTitle}
      </h2>

      <ol ref={logRef} className={styles.log} aria-live="polite" aria-relevant="additions">
        <li className={styles.bubble} data-kind="question">
          <span className={styles.author}>{t.assistant}</span>
          {t.intro}
        </li>
        {state.entries.map((entry) => (
          <li key={entry.id} className={styles.bubble} data-kind={entry.kind}>
            <span className={styles.author}>{entry.kind === "user" ? t.you : t.assistant}</span>
            {entry.text}
            {entry.links && entry.links.length > 0 && (
              <ArticleLinks links={entry.links} language={language} />
            )}
          </li>
        ))}
      </ol>

      {state.busy && <Progress steps={state.steps} language={language} />}

      {state.error && (
        <p className={styles.error} role="alert">
          {t.errors[state.error]}
        </p>
      )}

      {state.entries.length === 0 && (
        <div className={styles.suggestions}>
          {t.suggestions.map((s) => (
            <button key={s} type="button" className={styles.chip} onClick={() => submit(s)}>
              {s}
            </button>
          ))}
        </div>
      )}

      {hasPlans && !state.busy && (
        <a className={styles.toPlans} href="#plans">
          {t.toPlans} <span aria-hidden="true">↓</span>
        </a>
      )}

      <form className={styles.composer} onSubmit={onSubmit}>
        <label htmlFor="message" className={styles.srOnly}>
          {t.placeholder}
        </label>
        <textarea
          id="message"
          ref={inputRef}
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={onKeyDown}
          placeholder={t.placeholder}
          maxLength={MAX_CHARS}
          rows={2}
          disabled={state.busy || !isReady}
        />
        <button type="submit" className={styles.send} disabled={state.busy || !draft.trim()}>
          {state.busy ? t.sending : t.send}
        </button>
      </form>
    </section>
  );
}

interface ProgressProps {
  readonly steps: readonly string[];
  readonly language: Language;
}

function Progress({ steps, language }: ProgressProps) {
  const t = MESSAGES[language];
  return (
    <div className={styles.progress} role="status" aria-label={t.sending}>
      <span className={styles.pulse} aria-hidden />
      <ul>
        {steps.map((node, i) => (
          <li key={`${node}-${i}`} data-current={i === steps.length - 1 || undefined}>
            {Object.hasOwn(t.steps, node) ? t.steps[node] : node}
          </li>
        ))}
      </ul>
    </div>
  );
}
