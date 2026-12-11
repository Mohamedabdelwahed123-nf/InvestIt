import { act, renderHook, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { ANSWER_FIXTURE } from "@/lib/fixtures";

import { chatReducer, INITIAL_STATE, newSessionId, useChat } from "./useChat";

const SESSION_PATTERN = /^[A-Za-z0-9_-]{8,64}$/;

function sse(event: string, data: unknown): Response {
  const body = `event: ${event}\ndata: ${JSON.stringify({ success: true, data, error: null })}\n\n`;
  return new Response(body, { headers: { "Content-Type": "text/event-stream" } });
}

describe("chatReducer", () => {
  it("adds the user message and starts a turn", () => {
    const state = chatReducer(INITIAL_STATE, { type: "sent", text: "hello" });
    expect(state.entries).toEqual([{ id: 1, kind: "user", text: "hello" }]);
    expect(state.busy).toBe(true);
    expect(INITIAL_STATE.entries).toEqual([]); // not mutated
  });

  it("records progress only while busy", () => {
    expect(chatReducer(INITIAL_STATE, { type: "progress", node: "intake" })).toBe(INITIAL_STATE);
    const busy = chatReducer(INITIAL_STATE, { type: "sent", text: "x" });
    expect(chatReducer(busy, { type: "progress", node: "intake" }).steps).toEqual(["intake"]);
  });

  it("stores the answer and its text", () => {
    const busy = chatReducer(INITIAL_STATE, { type: "sent", text: "x" });
    const done = chatReducer(busy, {
      type: "finished",
      result: { kind: "answer", answer: ANSWER_FIXTURE },
    });
    expect(done.answer).toBe(ANSWER_FIXTURE);
    expect(done.entries.at(-1)).toMatchObject({ kind: "answer", text: ANSWER_FIXTURE.answer });
    expect(done.busy).toBe(false);
  });

  it("clears the previous results when a new turn starts", () => {
    const busy = chatReducer(INITIAL_STATE, { type: "sent", text: "x" });
    const answered = chatReducer(busy, {
      type: "finished",
      result: { kind: "answer", answer: ANSWER_FIXTURE },
    });
    expect(answered.answer).toBe(ANSWER_FIXTURE);

    const next = chatReducer(answered, { type: "sent", text: "change to 5000 TND" });
    expect(next.answer).toBeNull();
    expect(answered.answer).toBe(ANSWER_FIXTURE); // the previous state is untouched
  });

  it("keeps the error code", () => {
    const busy = chatReducer(INITIAL_STATE, { type: "sent", text: "x" });
    const done = chatReducer(busy, { type: "finished", result: { kind: "error", code: "network" } });
    expect(done.error).toBe("network");
    expect(done.entries).toHaveLength(1);
  });

  it("ignores a late result after a reset", () => {
    const state = chatReducer(INITIAL_STATE, {
      type: "finished",
      result: { kind: "error", code: "network" },
    });
    expect(state).toBe(INITIAL_STATE);
  });
});

describe("newSessionId", () => {
  it("matches the backend's session id pattern and is random", () => {
    const a = newSessionId();
    expect(a).toMatch(SESSION_PATTERN);
    expect(newSessionId()).not.toBe(a);
  });
});

describe("useChat", () => {
  it("runs a question turn then an answer turn on the same session", async () => {
    const fetchImpl = vi
      .fn()
      .mockResolvedValueOnce(sse("question", { field: "months", question: "How long?", language: "en" }))
      .mockResolvedValueOnce(sse("answer", ANSWER_FIXTURE));
    const { result } = renderHook(() => useChat("http://api.test", fetchImpl));

    await act(() => result.current.send("I have 1000 TND"));
    expect(result.current.state.entries.map((e) => e.kind)).toEqual(["user", "question"]);

    await act(() => result.current.send("12 months"));
    expect(result.current.state.answer).toEqual(ANSWER_FIXTURE);

    const sessions = fetchImpl.mock.calls.map(([, init]) => JSON.parse(init.body).session_id);
    expect(sessions[0]).toMatch(SESSION_PATTERN);
    expect(sessions[1]).toBe(sessions[0]);
  });

  it("ignores blank messages", async () => {
    const fetchImpl = vi.fn();
    const { result } = renderHook(() => useChat("http://api.test", fetchImpl));
    await act(() => result.current.send("   "));
    expect(fetchImpl).not.toHaveBeenCalled();
  });

  it("starts a new session after reset", async () => {
    const fetchImpl = vi.fn(async () => sse("question", { field: "amount", question: "?", language: "en" }));
    const { result } = renderHook(() => useChat("http://api.test", fetchImpl));

    await act(() => result.current.send("hi"));
    act(() => result.current.reset());
    expect(result.current.state).toEqual(INITIAL_STATE);
    await act(() => result.current.send("hi again"));

    const calls = fetchImpl.mock.calls as unknown as [string, RequestInit][];
    const [first, second] = calls.map(([, init]) => JSON.parse(String(init.body)).session_id);
    expect(second).not.toBe(first);
  });

  it("surfaces a network failure", async () => {
    const fetchImpl = vi.fn(async () => {
      throw new TypeError("Failed to fetch");
    });
    const { result } = renderHook(() => useChat("http://api.test", fetchImpl));
    await act(() => result.current.send("hi"));
    await waitFor(() => expect(result.current.state.error).toBe("network"));
  });
});
