/**
 * Wire types of the exchange pages (`/bourse`).
 *
 * Prices are decimal strings and rates are fractions ("0.05" = 5%). All money is computed by the
 * server: this browser only sends the list of pretend orders and shows the answer.
 */

export interface Point {
  readonly day: string;
  readonly value: string;
}

export interface Stock {
  readonly ticker: string;
  readonly name: string;
  readonly close: string;
  /** Last day this share was traded: many do not trade every day. */
  readonly day: string;
  readonly change_rate: string | null;
  readonly year_change_rate: string | null;
  /** Last very large move between two trades: maybe a split, so no yearly gain is given. */
  readonly jump_day: string | null;
}

export interface ExchangeIndex {
  readonly value: string;
  readonly change_rate: string | null;
  readonly year_change_rate: string | null;
  readonly history: readonly Point[];
}

export interface Exchange {
  /** Latest trading day; null before any download. */
  readonly session: string | null;
  readonly source: string;
  readonly start_cash: string;
  readonly fee_rate: string;
  readonly index: ExchangeIndex | null;
  readonly up: readonly string[];
  readonly down: readonly string[];
  readonly stocks: readonly Stock[];
}

export interface CompanyNews {
  readonly title: string;
  readonly url: string;
  readonly published: string;
  readonly source: string;
}

/** The same amount in the average bond fund over the same days. */
export interface Comparison {
  readonly start: string;
  readonly end: string;
  readonly amount: string;
  readonly value: string;
  readonly fund_value: string;
  readonly fund_count: number;
}

export interface StockDetail {
  readonly stock: Stock;
  readonly url: string;
  readonly history: readonly Point[];
  readonly low: string;
  readonly high: string;
  readonly worst_fall_rate: string;
  readonly comparison: Comparison | null;
  readonly news: readonly CompanyNews[];
}

export type Side = "buy" | "sell";

export interface Order {
  readonly ticker: string;
  readonly side: Side;
  readonly quantity: number;
  readonly day: string;
}

export interface Trade extends Order {
  readonly price: string;
  readonly fee: string;
  readonly total: string;
}

export interface Position {
  readonly ticker: string;
  readonly quantity: number;
  readonly average_cost: string;
  readonly price: string;
  readonly value: string;
  readonly gain: string;
  readonly gain_rate: string;
}

export interface Portfolio {
  readonly cash: string;
  readonly value: string;
  readonly gain: string;
  readonly gain_rate: string;
  readonly fees: string;
  readonly positions: readonly Position[];
  readonly trades: readonly Trade[];
  readonly history: readonly Point[];
  readonly comparison: Comparison | null;
}

export interface Alert {
  readonly ticker: string;
  readonly side: "above" | "below";
  readonly price: string;
  readonly since: string;
}

export interface AlertResult {
  readonly ticker: string;
  readonly reached: Point | null;
}
