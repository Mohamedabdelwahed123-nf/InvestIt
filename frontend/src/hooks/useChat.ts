"use client";

/**
 * Conversation state for one chat session.
 *
 * The session id is a random UUID created on the first send (never during render) and kept in
 * memory only: a reload starts a new conversation. State changes go through a pure reducer.
 */

import { useCallback, useEffect, useReducer, useRef } from "react";

import { sendChat } from "@/lib/api";
import type { AnswerPayload, ArticleLink, ChatErrorCode, TurnResult } from "@/lib/types";

export type EntryKind = "user" | "question" | "answer";

export interface ChatEntry {
  readonly id: number;
  readonly kind: EntryKind;
  readonly text: string;
  readonly links?: readonly ArticleLink[];
}

export interface ChatState {
  readonly entries: readonly ChatEntry[];
  readonly busy: boolean;
  readonly steps: readonly string[];
  readonly answer: AnswerPayload | null;
  readonly error: ChatErrorCode | null;
  readonly nextId: number;
}

export type ChatAction =
  | { readonly type: "sent"; readonly text: string }
  | { readonly type: "progress"; readonly node: string }
  | { readonly type: "finished"; readonly result: TurnResult }
  | { readonly type: "reset" };

export const INITIAL_STATE: ChatState = {
  entries: [],
  busy: false,
  steps: [],
  answer: null,
  error: null,
  nextId: 1,
};

function withEntry(
  state: ChatState,
  kind: EntryKind,
  text: string,
  links?: readonly ArticleLink[],
): ChatState {
  return {
    ...state,
    entries: [...state.entries, { id: state.nextId, kind, text, ...(links && { links }) }],
    nextId: state.nextId + 1,
  };
}

function finish(state: ChatState, result: TurnResult): ChatState {
  const done = { ...state, busy: false };
  switch (result.kind) {
    case "question":
      return withEntry(done, "question", result.question.question);
    case "answer": {
      const { kind, answer, links } = result.answer;
      const next = withEntry(done, "answer", answer, links);
      // A price answer lives in the conversation only: there are no plans to show beside it.
      return kind === "market" ? next : { ...next, answer: result.answer };
    }
    case "error":
      return { ...done, error: result.code };
  }
}

export function chatReducer(state: ChatState, action: ChatAction): ChatState {
  switch (action.type) {
    case "sent":
      // A new turn makes the last results stale (the saver may be changing the amount).
      return {
        ...withEntry(state, "user", action.text),
        busy: true,
        steps: [],
        error: null,
        answer: null,
      };
    case "progress":
      return state.busy ? { ...state, steps: [...state.steps, action.node] } : state;
    case "finished":
      return state.busy ? finish(state, action.result) : state;
    case "reset":
      return INITIAL_STATE;
  }
}

export function newSessionId(): string {
  return `web-${crypto.randomUUID()}`;
}

export interface UseChat {
  readonly state: ChatState;
  readonly send: (text: string) => Promise<void>;
  readonly reset: () => void;
}

export function useChat(baseUrl: string, fetchImpl?: typeof fetch): UseChat {
  const [state, dispatch] = useReducer(chatReducer, INITIAL_STATE);
  const session = useRef<string | null>(null);
  const inFlight = useRef<AbortController | null>(null);

  useEffect(() => () => inFlight.current?.abort(), []);

  const send = useCallback(
    async (raw: string) => {
      const text = raw.trim();
      if (!text || inFlight.current) return;
      session.current ??= newSessionId();
      const controller = new AbortController();
      inFlight.current = controller;
      dispatch({ type: "sent", text });
      const result = await sendChat({
        baseUrl,
        sessionId: session.current,
        message: text,
        signal: controller.signal,
        fetchImpl,
        onProgress: ({ node }) => dispatch({ type: "progress", node }),
      });
      if (inFlight.current === controller) {
        inFlight.current = null;
        dispatch({ type: "finished", result });
      }
    },
    [baseUrl, fetchImpl],
  );

  const reset = useCallback(() => {
    inFlight.current?.abort();
    inFlight.current = null;
    session.current = null;
    dispatch({ type: "reset" });
  }, []);

  return { state, send, reset };
}
