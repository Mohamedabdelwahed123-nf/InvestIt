/**
 * Client and wire types of the price watch (`/market`).
 *
 * Prices and percents arrive as decimal strings. Nothing from the network is trusted: a payload
 * that does not have the expected shape becomes a `bad_response` error, and article links must
 * be http(s) before they can become an `href`.
 */

import type { Language } from "./types";
import { isDecimal, isListOf, isNumber, isObject, isOneOf, isString, isWebUrl } from "./validate";

export const VOTES = ["up", "down", "same", "missing"] as const;
export type Vote = (typeof VOTES)[number];
export type VoteCounts = Readonly<Record<Vote, number>>;

export const DIRECTIONS = ["up", "down", "shortage", "stable", "info"] as const;
export type Direction = (typeof DIRECTIONS)[number];

export type Name = Readonly<Record<Language, string>>;

export interface PricePoint {
  readonly period: string;
  readonly price_tnd: string;
}

export interface ProductPrice extends PricePoint {
  readonly kind: "wholesale" | "official";
  readonly previous_tnd: string | null;
  /** Change over one year, already in percent ("-22.5"). */
  readonly change_percent: string | null;
  readonly source: string;
  readonly url: string;
}

export interface Season {
  readonly direction: "up" | "down";
  readonly from_month: number;
  readonly to_month: number;
  readonly median_percent: string;
  readonly years: number;
}

export interface Product {
  readonly id: string;
  readonly category: string;
  readonly name: Name;
  readonly unit: Name;
  readonly price: ProductPrice | null;
  readonly history: readonly PricePoint[];
  readonly season: Season | null;
  readonly votes: VoteCounts;
}

export interface MarketCategory {
  readonly id: string;
  readonly name: Name;
}

export interface Market {
  readonly updated: string | null;
  readonly categories: readonly MarketCategory[];
  readonly products: readonly Product[];
}

export interface NewsItem {
  readonly title: string;
  readonly url: string;
  readonly published: string;
  readonly source: string;
  readonly language: string;
  readonly direction: Direction;
  /** The source announces or expects it; it has not happened yet. */
  readonly expected: boolean;
  readonly products: readonly string[];
}

export type MarketErrorCode = "rate_limited" | "network" | "bad_response" | "refused";
export type Loaded<T> =
  | { readonly ok: true; readonly data: T }
  | { readonly ok: false; readonly code: MarketErrorCode };

const NEWS_LIMIT = 100;
const PERIOD = /^\d{4}-(0[1-9]|1[0-2])$/;
const DAY = /^\d{4}-\d{2}-\d{2}$/;
const RATE_LIMITED = 429;

const isPeriod = (v: unknown): boolean => isString(v) && PERIOD.test(v);
const isDay = (v: unknown): boolean => isString(v) && DAY.test(v);
const isMonth = (v: unknown): boolean => isNumber(v) && Number(v) >= 1 && Number(v) <= 12;
const isName = (v: unknown): boolean => isObject(v) && isString(v.fr) && isString(v.en);
const orNull = (check: (v: unknown) => boolean) => (v: unknown) => v === null || check(v);

const isPoint = (v: unknown): boolean =>
  isObject(v) && isPeriod(v.period) && isDecimal(v.price_tnd);

const isPrice = (v: unknown): boolean =>
  isPoint(v) &&
  isObject(v) &&
  isOneOf(v.kind, ["wholesale", "official"]) &&
  orNull(isDecimal)(v.previous_tnd) &&
  orNull(isDecimal)(v.change_percent) &&
  isString(v.source) &&
  isWebUrl(v.url);

const isSeason = (v: unknown): boolean =>
  isObject(v) &&
  isOneOf(v.direction, ["up", "down"]) &&
  isMonth(v.from_month) &&
  isMonth(v.to_month) &&
  isDecimal(v.median_percent) &&
  isNumber(v.years);

const isVoteCounts = (v: unknown): v is VoteCounts =>
  isObject(v) && VOTES.every((vote) => isNumber(v[vote]));

const isProduct = (v: unknown): boolean =>
  isObject(v) &&
  isString(v.id) &&
  isString(v.category) &&
  isName(v.name) &&
  isName(v.unit) &&
  orNull(isPrice)(v.price) &&
  isListOf(v.history, isPoint) &&
  orNull(isSeason)(v.season) &&
  isVoteCounts(v.votes);

const isMarket = (v: unknown): v is Market =>
  isObject(v) &&
  orNull(isDay)(v.updated) &&
  isListOf(v.categories, (c) => isObject(c) && isString(c.id) && isName(c.name)) &&
  isListOf(v.products, isProduct);

const isNews = (v: unknown): v is readonly NewsItem[] =>
  isListOf(
    v,
    (n) =>
      isObject(n) &&
      isString(n.title) &&
      isWebUrl(n.url) &&
      isDay(n.published) &&
      isString(n.source) &&
      isString(n.language) &&
      isOneOf(n.direction, DIRECTIONS) &&
      typeof n.expected === "boolean" &&
      isListOf(n.products, isString),
  );

const failed = (code: MarketErrorCode) => ({ ok: false, code }) as const;

export class MarketClient {
  constructor(
    private readonly baseUrl: string,
    private readonly fetchImpl: typeof fetch = (...args) => fetch(...args),
  ) {}

  market = (): Promise<Loaded<Market>> => this.call("/market", isMarket);

  news = (): Promise<Loaded<readonly NewsItem[]>> =>
    this.call(`/market/news?limit=${NEWS_LIMIT}`, isNews);

  vote = (productId: string, voterId: string, vote: Vote): Promise<Loaded<VoteCounts>> =>
    this.call("/market/votes", isVoteCounts, { product_id: productId, voter_id: voterId, vote });

  suggest = (name: string, category: string, voterId: string): Promise<Loaded<unknown>> =>
    this.call("/market/suggestions", isObject, { name, category, voter_id: voterId });

  /** GET, or POST when there is a body. Never throws. */
  private async call<T>(
    path: string,
    check: (v: unknown) => v is T,
    body?: Readonly<Record<string, string>>,
  ): Promise<Loaded<T>> {
    let response: Response;
    try {
      response = await this.fetchImpl(`${this.baseUrl}${path}`, {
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
    if (!response.ok) return failed("refused");
    try {
      const envelope: unknown = await response.json();
      const data = isObject(envelope) && envelope.success === true ? envelope.data : undefined;
      return check(data) ? { ok: true, data } : failed("bad_response");
    } catch {
      return failed("bad_response");
    }
  }
}

/** Lower case without accents, so "pates" finds "Pâtes" and "oeuf" finds "Œufs". */
export function searchKey(text: string): string {
  return text
    .toLowerCase()
    .replaceAll("œ", "oe")
    .normalize("NFD")
    .replace(/\p{M}/gu, "")
    .trim();
}

/** Products whose French or English name contains the search, in either language. */
export function searchProducts(products: readonly Product[], search: string): readonly Product[] {
  const key = searchKey(search);
  if (!key) return products;
  return products.filter((p) => searchKey(p.name.fr).includes(key) || searchKey(p.name.en).includes(key));
}

/** Products with a seasonal move, the largest first. */
export function seasonal(products: readonly Product[]): readonly (Product & { season: Season })[] {
  const size = (p: { season: Season }) => Math.abs(Number(p.season.median_percent)); // order only
  return products
    .filter((p): p is Product & { season: Season } => p.season !== null)
    .toSorted((a, b) => size(b) - size(a));
}
