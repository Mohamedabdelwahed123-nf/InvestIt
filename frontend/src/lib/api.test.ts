// @vitest-environment node
import { describe, expect, it, vi } from "vitest";

import { sendChat } from "./api";
import { ANSWER_FIXTURE } from "./fixtures";

const encoder = new TextEncoder();

function frame(event: string, data: unknown): string {
  return `event: ${event}\ndata: ${JSON.stringify({ success: true, data, error: null })}\n\n`;
}

function streamOf(chunks: string[]): ReadableStream<Uint8Array> {
  return new ReadableStream({
    start(controller) {
      chunks.forEach((c) => controller.enqueue(encoder.encode(c)));
      controller.close();
    },
  });
}

function sseResponse(chunks: string[]): Response {
  return new Response(streamOf(chunks), {
    status: 200,
    headers: { "Content-Type": "text/event-stream; charset=utf-8" },
  });
}

function jsonResponse(status: number, code: string): Response {
  const body = { success: false, data: null, error: { code, message: "x", details: null } };
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function call(fetchImpl: typeof fetch, onProgress = vi.fn()) {
  return sendChat({
    baseUrl: "http://api.test",
    sessionId: "session-0123456789",
    message: "I have 1000 TND",
    onProgress,
    fetchImpl,
  });
}

const QUESTION = { field: "months", question: "How long?", language: "en" };

describe("sendChat", () => {
  it("posts the session and message as JSON", async () => {
    const fetchImpl = vi.fn(async () => sseResponse([frame("question", QUESTION)]));
    await call(fetchImpl as unknown as typeof fetch);

    const [url, init] = fetchImpl.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe("http://api.test/chat");
    expect(init.method).toBe("POST");
    expect(JSON.parse(String(init.body))).toEqual({
      session_id: "session-0123456789",
      message: "I have 1000 TND",
    });
  });

  it("reports progress then returns the question", async () => {
    const onProgress = vi.fn();
    const fetchImpl = async () =>
      sseResponse([frame("progress", { node: "intake", step: "Reading" }), frame("question", QUESTION)]);

    const result = await call(fetchImpl, onProgress);

    expect(onProgress).toHaveBeenCalledWith({ node: "intake", step: "Reading" });
    expect(result).toEqual({ kind: "question", question: QUESTION });
  });

  it("returns as soon as the final event arrives, even if the stream stays open", async () => {
    let cancelled = false;
    const neverCloses = new ReadableStream<Uint8Array>({
      start(controller) {
        controller.enqueue(encoder.encode(frame("question", QUESTION)));
      },
      cancel() {
        cancelled = true;
      },
    });
    const fetchImpl = async () =>
      new Response(neverCloses, { headers: { "Content-Type": "text/event-stream" } });

    const result = await call(fetchImpl);

    expect(result).toEqual({ kind: "question", question: QUESTION });
    expect(cancelled).toBe(true);
  });

  it("returns bad_response when an answer value is not a decimal string", async () => {
    const broken = structuredClone(ANSWER_FIXTURE) as unknown as {
      plans: { cautious: { allocations: { amount_tnd: unknown }[] } };
    };
    broken.plans.cautious.allocations[0].amount_tnd = 700.5;
    const result = await call(async () => sseResponse([frame("answer", broken)]));
    expect(result).toEqual({ kind: "error", code: "bad_response" });
  });

  it("parses events split across network chunks", async () => {
    const whole = frame("answer", ANSWER_FIXTURE);
    const fetchImpl = async () => sseResponse([whole.slice(0, 17), whole.slice(17, 400), whole.slice(400)]);

    const result = await call(fetchImpl);

    expect(result.kind).toBe("answer");
    if (result.kind === "answer") {
      expect(result.answer.plans?.growth.allocations).toHaveLength(3);
    }
  });

  it("maps an error event to its code", async () => {
    const body = { success: false, data: null, error: { code: "internal_error", message: "x" } };
    const fetchImpl = async () => sseResponse([`event: error\ndata: ${JSON.stringify(body)}\n\n`]);

    expect(await call(fetchImpl)).toEqual({ kind: "error", code: "internal_error" });
  });

  it.each([
    [409, "conflict"],
    [413, "too_large"],
    [422, "invalid_request"],
    [429, "rate_limited"],
    [500, "internal_error"],
  ])("maps HTTP %i to %s", async (status, code) => {
    const fetchImpl = async () => jsonResponse(status, code);
    expect(await call(fetchImpl)).toEqual({ kind: "error", code });
  });

  it("treats an unknown error code as internal_error", async () => {
    const fetchImpl = async () => jsonResponse(418, "teapot");
    expect(await call(fetchImpl)).toEqual({ kind: "error", code: "internal_error" });
  });

  it("returns network when the request cannot be sent", async () => {
    const fetchImpl = async () => {
      throw new TypeError("Failed to fetch");
    };
    expect(await call(fetchImpl)).toEqual({ kind: "error", code: "network" });
  });

  it("returns aborted when the caller cancels", async () => {
    const fetchImpl = async () => {
      throw new DOMException("The operation was aborted.", "AbortError");
    };
    expect(await call(fetchImpl)).toEqual({ kind: "error", code: "aborted" });
  });

  it("returns bad_response when the stream ends without a final event", async () => {
    const fetchImpl = async () => sseResponse([frame("progress", { node: "intake", step: "x" })]);
    expect(await call(fetchImpl)).toEqual({ kind: "error", code: "bad_response" });
  });

  it("returns bad_response on malformed JSON", async () => {
    const fetchImpl = async () => sseResponse(["event: answer\ndata: {not json\n\n"]);
    expect(await call(fetchImpl)).toEqual({ kind: "error", code: "bad_response" });
  });

  it("returns bad_response when an answer misses required fields", async () => {
    const fetchImpl = async () => sseResponse([frame("answer", { answer: "hi" })]);
    expect(await call(fetchImpl)).toEqual({ kind: "error", code: "bad_response" });
  });

  it("returns bad_response when the server does not stream events", async () => {
    const fetchImpl = async () =>
      new Response("<html></html>", { status: 200, headers: { "Content-Type": "text/html" } });
    expect(await call(fetchImpl)).toEqual({ kind: "error", code: "bad_response" });
  });
});
