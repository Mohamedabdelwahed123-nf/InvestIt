/** One JSON call to the backend. Never throws; an unexpected payload is an error, not data. */

import { isObject, isString } from "./validate";

export type RequestErrorCode = "rate_limited" | "network" | "bad_response" | "refused";
export interface Failure {
  readonly ok: false;
  readonly code: RequestErrorCode;
  /** The server's own reason, when it refused ("not_enough_cash"). */
  readonly reason?: string;
}
export type Loaded<T> = { readonly ok: true; readonly data: T } | Failure;

const RATE_LIMITED = 429;

const failed = (code: RequestErrorCode, reason?: string): Failure => ({
  ok: false,
  code,
  ...(reason && { reason }),
});

async function envelopeOf(response: Response): Promise<Record<string, unknown>> {
  try {
    const body: unknown = await response.json();
    return isObject(body) ? body : {};
  } catch {
    return {};
  }
}

/** GET, or POST when there is a body. */
export async function request<T>(
  fetchImpl: typeof fetch,
  url: string,
  check: (v: unknown) => v is T,
  body?: object,
): Promise<Loaded<T>> {
  let response: Response;
  try {
    response = await fetchImpl(url, {
      ...(body && {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      }),
    });
  } catch {
    return failed("network");
  }
  if (response.status === RATE_LIMITED) return failed("rate_limited");
  const { success, data, error } = await envelopeOf(response);
  if (!response.ok) {
    return failed("refused", isObject(error) && isString(error.message) ? error.message : undefined);
  }
  return success === true && check(data) ? { ok: true, data } : failed("bad_response");
}
