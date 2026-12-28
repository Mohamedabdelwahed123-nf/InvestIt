/** Made-up exchange data for the tests. */

import type { Comparison, Exchange, Order, Portfolio, Stock, StockDetail } from "./bourse";

export const SESSION = "2026-12-25";

export const stock = (ticker: string, name: string, part: Partial<Stock> = {}): Stock => ({
  ticker,
  name,
  close: "12.500",
  day: SESSION,
  change_rate: "0.02",
  year_change_rate: "-0.1",
  jump_day: null,
  ...part,
});

export const EXCHANGE_FIXTURE: Exchange = {
  session: SESSION,
  source: "SAMPLE",
  start_cash: "10000",
  fee_rate: "0.01",
  index: {
    value: "19056.66",
    change_rate: "-0.005",
    year_change_rate: "0.422",
    history: [
      { day: "2026-01-02", value: "13400" },
      { day: "2026-06-30", value: "13000" },
      { day: SESSION, value: "19056.66" },
    ],
  },
  up: ["AAA"],
  down: [],
  stocks: [
    stock("AAA", "Société Alpha"),
    stock("BBB", "Bêta", { day: "2026-12-20", close: "3.200" }),
  ],
};

export const COMPARISON: Comparison = {
  start: "2026-01-02",
  end: SESSION,
  amount: "1000",
  value: "900.000",
  fund_value: "1070.500",
  fund_count: 20,
};

export const detail = (s: Stock): StockDetail => ({
  stock: s,
  url: "https://example.com/share",
  history: [
    { day: "2026-01-02", value: "14.000" },
    { day: SESSION, value: s.close },
  ],
  low: "11.000",
  high: "15.000",
  worst_fall_rate: "-0.2667",
  comparison: COMPARISON,
  news: [
    { title: "Alpha publie", url: "https://example.com/a", published: SESSION, source: "Journal" },
  ],
});

/** What the server answers for these orders, with fixed amounts. */
export const portfolio = (orders: readonly Order[]): Portfolio => ({
  cash: orders.length ? "8737.500" : "10000.000",
  value: orders.length ? "9987.500" : "10000.000",
  gain: orders.length ? "-12.500" : "0.000",
  gain_rate: orders.length ? "-0.00125" : "0",
  fees: orders.length ? "12.500" : "0.000",
  positions: orders.map((o) => ({
    ticker: o.ticker,
    quantity: o.quantity,
    average_cost: "12.625",
    price: "12.500",
    value: "1250.000",
    gain: "-12.500",
    gain_rate: "-0.0099",
  })),
  trades: orders.map((o) => ({ ...o, price: "12.500", fee: "12.500", total: "1262.500" })),
  history: [{ day: SESSION, value: "9987.500" }],
  comparison: null,
});
