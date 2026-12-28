import { afterEach, describe, expect, it, vi } from "vitest";

import { BourseClient } from "./bourseClient";
import { EXCHANGE_FIXTURE } from "./bourseFixtures";
import { ALERTS_KEY, ORDERS_KEY, savedAlerts, savedOrders, saveOrders } from "./wallet";

const answer = (body: unknown, status = 200) =>
  new BourseClient("http://api.test", vi.fn().mockResolvedValue(new Response(JSON.stringify(body), { status })));
const ok = (data: unknown) => answer({ success: true, data, error: null });
const ORDER = { ticker: "AAA", side: "buy", quantity: 3, day: "2026-12-25" } as const;

afterEach(() => {
  vi.restoreAllMocks();
  window.localStorage.clear();
});

describe("BourseClient", () => {
  it("accepts a valid session and refuses a broken one", async () => {
    expect(await ok(EXCHANGE_FIXTURE).exchange()).toEqual({ ok: true, data: EXCHANGE_FIXTURE });
    const broken = { ...EXCHANGE_FIXTURE, start_cash: 10000 };
    expect(await ok(broken).exchange()).toEqual({ ok: false, code: "bad_response" });
  });

  it("keeps the server's reason when an order is refused", async () => {
    const refused = answer({ success: false, error: { message: "not_enough_cash" } }, 409);
    expect(await refused.portfolio([ORDER])).toEqual({
      ok: false,
      code: "refused",
      reason: "not_enough_cash",
    });
  });

  it("reports an unreadable answer, a limit and a dead network", async () => {
    const client = (fetchImpl: typeof fetch) => new BourseClient("http://api.test", fetchImpl);
    const html = vi.fn().mockResolvedValue(new Response("<html>", { status: 502 }));
    expect(await client(html).news()).toEqual({ ok: false, code: "refused" });
    expect(await answer({}, 429).news()).toEqual({ ok: false, code: "rate_limited" });
    const dead = vi.fn().mockRejectedValue(new TypeError());
    expect(await client(dead).stock("AAA")).toEqual({ ok: false, code: "network" });
  });
});

describe("the browser's wallet", () => {
  it("reads back valid orders only", () => {
    saveOrders([ORDER]);
    expect(savedOrders()).toEqual([ORDER]);
    window.localStorage.setItem(ORDERS_KEY, JSON.stringify([ORDER, { ...ORDER, quantity: 1.5 }]));
    expect(savedOrders()).toEqual([ORDER]);
    window.localStorage.setItem(ALERTS_KEY, "{broken");
    expect(savedAlerts()).toEqual([]);
  });

  it("survives a full storage", () => {
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new DOMException("full");
    });
    expect(() => saveOrders([ORDER])).not.toThrow();
  });
});
