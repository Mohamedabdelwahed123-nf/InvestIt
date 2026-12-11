"use client";

/**
 * Interface language, French by default, remembered in localStorage.
 *
 * A tiny external store read with useSyncExternalStore: the server snapshot is always "fr" (no
 * hydration mismatch) and the saved choice applies right after hydration. If storage is disabled
 * (private mode) the choice is kept in memory for the page's lifetime.
 */

import { useCallback, useSyncExternalStore } from "react";

import type { Language } from "@/lib/types";

export const LANGUAGE_KEY = "invesit.language";
const DEFAULT_LANGUAGE: Language = "fr";

const listeners = new Set<() => void>();
let memory: Language | null = null;

function isLanguage(value: unknown): value is Language {
  return value === "fr" || value === "en";
}

function readSaved(): Language | null {
  try {
    const saved = window.localStorage.getItem(LANGUAGE_KEY);
    return isLanguage(saved) ? saved : null;
  } catch {
    return null;
  }
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  window.addEventListener("storage", listener);
  return () => {
    listeners.delete(listener);
    window.removeEventListener("storage", listener);
  };
}

const getSnapshot = (): Language => memory ?? readSaved() ?? DEFAULT_LANGUAGE;
const getServerSnapshot = (): Language => DEFAULT_LANGUAGE;

export function useLanguage(): readonly [Language, (next: Language) => void] {
  const language = useSyncExternalStore(subscribe, getSnapshot, getServerSnapshot);
  const setLanguage = useCallback((next: Language) => {
    memory = next;
    try {
      window.localStorage.setItem(LANGUAGE_KEY, next);
    } catch {
      // storage disabled: the in-memory choice lasts for this page only
    }
    listeners.forEach((listener) => listener());
  }, []);
  return [language, setLanguage] as const;
}
