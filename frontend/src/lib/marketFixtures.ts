/** Made-up price data for the tests (never shown on the site). */

import type { Market, NewsItem, Product } from "./market";
import type { AnswerPayload } from "./types";

const NO_VOTES = { up: 0, down: 0, same: 0, missing: 0 };

const TOMATO: Product = {
  id: "tomato",
  category: "vegetables",
  name: { fr: "Tomates", en: "Tomatoes" },
  unit: { fr: "kg", en: "kg" },
  price: {
    kind: "wholesale",
    price_tnd: "1.500",
    period: "2026-07",
    previous_tnd: "1.000",
    change_percent: "50.0",
    source: "SAMPLE",
    url: "https://example.com/report",
  },
  history: [
    { period: "2025-07", price_tnd: "1.000" },
    { period: "2026-07", price_tnd: "1.500" },
  ],
  season: { direction: "up", from_month: 12, to_month: 1, median_percent: "24.4", years: 4 },
  votes: { up: 2, down: 0, same: 1, missing: 0 },
};

const ONION: Product = {
  ...TOMATO,
  id: "onion",
  name: { fr: "Oignons", en: "Onions" },
  price: TOMATO.price && { ...TOMATO.price, change_percent: "-12.5" },
  season: { direction: "down", from_month: 12, to_month: 1, median_percent: "-8.0", years: 3 },
  votes: NO_VOTES,
};

const MILK: Product = {
  id: "milk",
  category: "dairy",
  name: { fr: "Lait demi-écrémé", en: "Semi-skimmed milk" },
  unit: { fr: "L", en: "L" },
  price: null,
  history: [],
  season: null,
  votes: NO_VOTES,
};

export const MARKET_FIXTURE: Market = {
  updated: "2026-12-26",
  categories: [
    { id: "vegetables", name: { fr: "Légumes", en: "Vegetables" } },
    { id: "dairy", name: { fr: "Produits laitiers", en: "Dairy" } },
  ],
  products: [TOMATO, ONION, MILK],
};

export function newsItem(n: number, changes: Partial<NewsItem> = {}): NewsItem {
  return {
    title: `Titre ${n}`,
    url: `https://example.com/${n}`,
    published: "2026-12-17",
    source: "Radio",
    language: "fr",
    direction: "up",
    expected: false,
    products: [],
    ...changes,
  };
}

export const MARKET_ANSWER: AnswerPayload = {
  kind: "market",
  answer: "Tomates : 1,500 DT/kg.",
  language: "fr",
  plans: null,
  simulations: null,
  simulation_error: null,
  data_sources: [],
  sources: [],
  disclaimer: "Ni une prévision, ni un conseil.",
  links: [
    {
      title: "غلاء الأسعار",
      url: "https://example.com/ar",
      source: "Radio",
      published: "2026-12-17",
    },
  ],
};
