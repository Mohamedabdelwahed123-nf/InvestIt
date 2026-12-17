/**
 * Client for `POST /chat`: sends one message and reads the Server-Sent Events stream.
 *
 * `EventSource` cannot POST, so the stream is read from `fetch` and parsed with
 * eventsource-parser. Every event's `data` is an envelope {success, data, error}. The stream
 * carries `progress`* then exactly one `question`, `answer` or `error`. Nothing from the network
 * is trusted: payloads are shape-checked before they reach the UI.
 */

import { createParser, type EventSourceMessage } from "eventsource-parser";

import type { ChatErrorCode, ProgressPayload, QuestionPayload, TurnResult } from "./types";
import { isAnswerPayload, isObject, isString } from "./validate";

export interface SendChatOptions {
  readonly baseUrl: string;
  readonly sessionId: string;
  readonly message: string;
  readonly onProgress: (progress: ProgressPayload) => void;
  readonly signal?: AbortSignal;
  readonly fetchImpl?: typeof fetch;
}

const SERVER_CODES: readonly ChatErrorCode[] = [
  "conflict",
  "too_large",
  "invalid_request",
  "rate_limited",
  "internal_error",
];

function isProgress(v: unknown): v is ProgressPayload {
  return isObject(v) && isString(v.node) && isString(v.step);
}

function isQuestion(v: unknown): v is QuestionPayload {
  return isObject(v) && isString(v.field) && isString(v.question) && isString(v.language);
}

function errorCode(envelope: unknown): ChatErrorCode {
  const code = isObject(envelope) && isObject(envelope.error) ? envelope.error.code : undefined;
  return SERVER_CODES.find((c) => c === code) ?? "internal_error";
}

const fail = (code: ChatErrorCode): TurnResult => ({ kind: "error", code });

/** Turn one SSE event into a final result, or null for progress events. */
function interpret(event: EventSourceMessage, onProgress: SendChatOptions["onProgress"]): TurnResult | null {
  let envelope: unknown;
  try {
    envelope = JSON.parse(event.data);
  } catch {
    return fail("bad_response");
  }
  const data = isObject(envelope) && envelope.success === true ? envelope.data : undefined;
  switch (event.event) {
    case "progress":
      if (isProgress(data)) onProgress(data);
      return null;
    case "question":
      return isQuestion(data) ? { kind: "question", question: data } : fail("bad_response");
    case "answer":
      return isAnswerPayload(data) ? { kind: "answer", answer: data } : fail("bad_response");
    case "error":
      return fail(errorCode(envelope));
    default:
      return null;
  }
}

async function readStream(
  body: ReadableStream<Uint8Array>,
  onProgress: SendChatOptions["onProgress"],
): Promise<TurnResult> {
  let result: TurnResult | null = null;
  const parser = createParser({
    onEvent(event) {
      result ??= interpret(event, onProgress);
    },
  });
  const reader = body.getReader();
  const decoder = new TextDecoder();
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    parser.feed(decoder.decode(value, { stream: true }));
    if (result) {
      // The turn is over: stop reading even if the server (or a proxy) keeps the stream open.
      await reader.cancel();
      return result;
    }
  }
  parser.feed(decoder.decode());
  return result ?? fail("bad_response");
}

async function httpError(response: Response): Promise<TurnResult> {
  try {
    return fail(errorCode(await response.json()));
  } catch {
    return fail("internal_error");
  }
}

function isAbort(error: unknown): boolean {
  return error instanceof DOMException && error.name === "AbortError";
}

/** Send one message; resolves with the turn's final event. Never throws. */
export async function sendChat(options: SendChatOptions): Promise<TurnResult> {
  const { baseUrl, sessionId, message, onProgress, signal, fetchImpl = fetch } = options;
  try {
    const response = await fetchImpl(`${baseUrl}/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
      body: JSON.stringify({ session_id: sessionId, message }),
      signal,
    });
    if (!response.ok) return await httpError(response);
    const type = response.headers.get("Content-Type") ?? "";
    if (!type.startsWith("text/event-stream") || !response.body) return fail("bad_response");
    return await readStream(response.body, onProgress);
  } catch (error: unknown) {
    return fail(isAbort(error) ? "aborted" : "network");
  }
}
