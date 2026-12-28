"use client";

/** An amount replayed on the past by the server. Asked again, after a short pause, on change. */

import { useCallback, useEffect, useState } from "react";

import type { Past, PastRequest } from "@/lib/bourse";
import type { BourseClient } from "@/lib/bourseClient";
import type { RequestErrorCode } from "@/lib/request";

const TYPING_PAUSE_MS = 350;

type Result =
  | { readonly status: "ready"; readonly past: Past; readonly request: PastRequest }
  | { readonly status: "error"; readonly code: RequestErrorCode };

export type PastState = { readonly status: "loading" } | Result;

export interface UsePast {
  /** The last result stays visible while a new one is computed: see `isUpdating`. */
  readonly state: PastState;
  readonly isUpdating: boolean;
  readonly retry: () => void;
}

export function usePast(client: BourseClient, request: PastRequest | null): UsePast {
  const [attempt, setAttempt] = useState(0);
  const [answered, setAnswered] = useState<{ key: string; result: Result } | null>(null);
  const body = request && JSON.stringify(request);
  const key = `${body}#${attempt}`;

  useEffect(() => {
    if (!body) return;
    let isCurrent = true;
    const asked = JSON.parse(body) as PastRequest;
    const timer = setTimeout(async () => {
      const loaded = await client.past(asked);
      if (!isCurrent) return;
      const result: Result = loaded.ok
        ? { status: "ready", past: loaded.data, request: asked }
        : { status: "error", code: loaded.code };
      setAnswered({ key, result });
    }, TYPING_PAUSE_MS);
    return () => {
      isCurrent = false;
      clearTimeout(timer);
    };
  }, [client, body, key]);

  const retry = useCallback(() => setAttempt((n) => n + 1), []);
  const isUpdating = body !== null && answered?.key !== key;
  const isRetrying = isUpdating && answered?.result.status === "error";
  return {
    state: answered && !isRetrying ? answered.result : { status: "loading" },
    isUpdating,
    retry,
  };
}
