"use client";

import { useSyncExternalStore } from "react";

/**
 * Whether a CSS media query matches. False on the server and wherever `matchMedia` is missing
 * (old browsers, jsdom), so the page always has a safe static fallback.
 */
export function useMediaQuery(query: string): boolean {
  return useSyncExternalStore(
    (onChange) => {
      if (typeof window.matchMedia !== "function") return () => {};
      const list = window.matchMedia(query);
      list.addEventListener("change", onChange);
      return () => list.removeEventListener("change", onChange);
    },
    () => typeof window.matchMedia === "function" && window.matchMedia(query).matches,
    () => false,
  );
}
