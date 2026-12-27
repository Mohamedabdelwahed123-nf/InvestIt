import { afterEach, describe, expect, it, vi } from "vitest";

import { formatDay, formatMonth, formatPeriod, formatSignedPercent } from "./format";
import { MarketClient, searchProducts, seasonal } from "./market";
import { MARKET_ANSWER, MARKET_FIXTURE, newsItem } from "./marketFixtures";
import { isAnswerPayload } from "./validate";
import { MY_VOTES_KEY, myVotes, rememberVotes, voterId } from "./voter";

const json = (data: unknown, status = 200) =>
  new Response(JSON.stringify({ success: true, data, error: null }), { status });

function client(response: Response | Error) {
  const fetchImpl = vi.fn(async () => {
    if (response instanceof Error) throw response;
    return response;
  });
  return { fetchImpl, api: new MarketClient("http://api.test", fetchImpl) };
}

afterEach(() => {
  vi.restoreAllMocks();
  window.localStorage.clear();
});

describe("MarketClient", () => {
  it("returns a valid market and valid news", async () => {
    expect(await client(json(MARKET_FIXTURE)).api.market()).toEqual({
      ok: true,
      data: MARKET_FIXTURE,
    });
    expect((await client(json([newsItem(1)])).api.news()).ok).toBe(true);
  });

  it.each([
    ["a script address", newsItem(1, { url: "javascript:alert(1)" })],
    ["an unknown direction", { ...newsItem(1), direction: "sideways" }],
    ["a missing title", { ...newsItem(1), title: undefined }],
  ])("refuses news with %s", async (_, item) => {
    expect(await client(json([item])).api.news()).toEqual({ ok: false, code: "bad_response" });
  });

  it("refuses a price that is not a decimal string", async () => {
    const [tomato] = MARKET_FIXTURE.products;
    const broken = { ...tomato, price: { ...tomato.price, price_tnd: 1.5 } };
    const result = await client(json({ ...MARKET_FIXTURE, products: [broken] })).api.market();
    expect(result).toEqual({ ok: false, code: "bad_response" });
  });

  it.each([
    [new TypeError("offline"), "network"],
    [json(null, 429), "rate_limited"],
    [json(null, 503), "refused"],
    [new Response("<html>"), "bad_response"],
    [new Response(JSON.stringify({ success: false, data: MARKET_FIXTURE })), "bad_response"],
  ])("turns a failure into a code (%#)", async (response, code) => {
    expect(await client(response).api.market()).toEqual({ ok: false, code });
  });

  it("posts a vote and a suggestion as JSON", async () => {
    const vote = client(json({ up: 1, down: 0, same: 0, missing: 0 }));
    expect((await vote.api.vote("milk", "v".repeat(16), "up")).ok).toBe(true);
    expect(vote.fetchImpl).toHaveBeenCalledWith(
      "http://api.test/market/votes",
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({ product_id: "milk", voter_id: "v".repeat(16), vote: "up" }),
      }),
    );
    expect((await client(json({ name: "Miel" })).api.suggest("Miel", "dairy", "v")).ok).toBe(true);
  });
});

describe("product lists", () => {
  const ids = (search: string) => searchProducts(MARKET_FIXTURE.products, search).map((p) => p.id);

  it("searches both languages without accents", () => {
    expect(ids("ECREME")).toEqual(["milk"]);
    expect(ids("tomatoes")).toEqual(["tomato"]);
    expect(ids("  ")).toHaveLength(3);
    expect(ids("xyz")).toEqual([]);
  });

  it("orders seasonal moves by size, whatever their sign", () => {
    expect(seasonal(MARKET_FIXTURE.products.toReversed()).map((p) => p.id)).toEqual([
      "tomato",
      "onion",
    ]);
  });
});

describe("voter", () => {
  it("keeps one random id and the votes already given", () => {
    const id = voterId();
    expect(id).toMatch(/^[A-Za-z0-9_-]{16,64}$/);
    expect(voterId()).toBe(id);
    rememberVotes({ milk: "missing" });
    expect(myVotes()).toEqual({ milk: "missing" });
  });

  it.each(["not json", "[]", '{"milk":"hack"}'])("ignores damaged saved votes: %s", (saved) => {
    window.localStorage.setItem(MY_VOTES_KEY, saved);
    expect(myVotes()).toEqual({});
  });

  it("still works when storage is disabled", () => {
    const refuse = () => {
      throw new Error("denied");
    };
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(refuse);
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(refuse);
    expect(voterId()).toBe(voterId());
    expect(myVotes()).toEqual({});
  });
});

describe("dates and changes", () => {
  it("formats them in both languages", () => {
    expect(formatDay("2026-12-17", "fr")).toBe("17 décembre 2026");
    expect(formatPeriod("2026-07", "en")).toBe("July 2026");
    expect(formatMonth(1, "fr")).toBe("janvier");
    expect(formatSignedPercent("-12.5", "en")).toBe("-12.5%");
    expect(formatSignedPercent("50.0", "fr").replace(/\s/g, " ")).toBe("+50 %");
  });

  it("shows an impossible date as it came", () => {
    expect(formatDay("2026-13-45", "fr")).toBe("2026-13-45");
  });
});

describe("price answers in the chat", () => {
  it("accepts article links, but only web addresses", () => {
    expect(isAnswerPayload(MARKET_ANSWER)).toBe(true);
    const [link] = MARKET_ANSWER.links!;
    const bad = { ...MARKET_ANSWER, links: [{ ...link, url: "javascript:alert(1)" }] };
    expect(isAnswerPayload(bad)).toBe(false);
    expect(isAnswerPayload({ ...MARKET_ANSWER, kind: "other" })).toBe(false);
  });
});
