/** Interface text of the prices page. Same wording rule as elsewhere: no verdict, no forecast. */

import type { Direction, MarketErrorCode, Vote } from "./market";
import type { Language } from "./types";

export type NewsFilter = "all" | Exclude<Direction, "info"> | "expected";
export const NEWS_FILTERS: readonly NewsFilter[] = [
  "all",
  "up",
  "down",
  "shortage",
  "stable",
  "expected",
];

export interface MarketText {
  readonly title: string;
  readonly intro: string;
  readonly updated: (day: string) => string;
  readonly sample: string;
  readonly loading: string;
  readonly retry: string;
  readonly errors: Readonly<Record<MarketErrorCode, string>>;
  readonly seasonUp: (from: string, to: string) => string;
  readonly seasonDown: (from: string, to: string) => string;
  readonly seasonNote: (years: number) => string;
  readonly seasonRow: (up: boolean, from: string, to: string) => string;
  readonly newsTitle: string;
  readonly filterLabel: string;
  readonly filters: Readonly<Record<NewsFilter, string>>;
  readonly tags: Readonly<Record<Direction, string>>;
  readonly expectedTag: string;
  readonly noNews: string;
  readonly more: string;
  readonly newTab: string;
  readonly productsTitle: string;
  readonly productsIntro: string;
  readonly search: string;
  readonly categoryLabel: string;
  readonly allCategories: string;
  readonly noProduct: (search: string) => string;
  readonly wholesale: string;
  readonly official: string;
  readonly noPrice: string;
  readonly overOneYear: string;
  readonly history: (from: string, to: string, low: string, high: string) => string;
  readonly voteLabel: (product: string) => string;
  readonly votes: Readonly<Record<Vote, string>>;
  readonly voteFailed: string;
  readonly suggestTitle: string;
  readonly suggestIntro: string;
  readonly suggestName: string;
  readonly suggestCategory: string;
  readonly suggestSend: string;
  readonly suggestSending: string;
  readonly suggestDone: string;
  readonly suggestInvalid: string;
  readonly footer: string;
}

const FR: MarketText = {
  title: "Prix du quotidien",
  intro:
    "Ce qui monte, ce qui baisse, ce qui manque en Tunisie : prix publiés, articles de presse et votes des lecteurs.",
  updated: (day) => `Actualités relevées le ${day}`,
  sample: "Données d'exemple (SAMPLE) : ces prix et ces titres sont fictifs.",
  loading: "Chargement des prix…",
  retry: "Réessayer",
  errors: {
    rate_limited: "Trop de demandes à la fois. Attendez une minute.",
    network: "Le serveur d'Invesit est injoignable. Vérifiez votre connexion ou qu'il est démarré.",
    bad_response: "Réponse inattendue du serveur.",
    refused: "Le serveur n'a pas pu répondre. Réessayez.",
  },
  seasonUp: (from, to) => `Ils montent souvent entre ${from} et ${to}`,
  seasonDown: (from, to) => `Ils baissent souvent entre ${from} et ${to}`,
  seasonNote: (years) =>
    `Prix de gros à Bir El Kassaa : même sens chaque année observée (${years} ans au moins), variation médiane. C'est le passé, pas une prévision.`,
  seasonRow: (up, from, to) => `${up ? "Monte" : "Baisse"} souvent entre ${from} et ${to}`,
  newsTitle: "Dans l'actualité",
  filterLabel: "Filtrer les articles",
  filters: {
    all: "Tout",
    up: "Hausses",
    down: "Baisses",
    shortage: "Pénuries",
    stable: "Stables",
    expected: "Annoncé",
  },
  tags: { up: "Hausse", down: "Baisse", shortage: "Pénurie", stable: "Stable", info: "Info" },
  expectedTag: "annoncé",
  noNews: "Aucun article de ce type ces 60 derniers jours.",
  more: "Voir plus d'articles",
  newTab: "(nouvel onglet)",
  productsTitle: "Les produits, par rayon",
  productsIntro:
    "Et dans votre magasin ? Votez : un vote par produit, anonyme, compté pendant 30 jours.",
  search: "Chercher un produit",
  categoryLabel: "Rayons",
  allCategories: "Tous",
  noProduct: (search) => `Aucun produit pour « ${search} ». Vous pouvez le proposer plus bas.`,
  wholesale: "gros",
  official: "officiel",
  noPrice: "Pas de prix officiel vérifié",
  overOneYear: "sur un an",
  history: (from, to, low, high) => `Prix mensuels de ${from} à ${to} : entre ${low} et ${high}`,
  voteLabel: (product) => `Votre avis sur le prix : ${product}`,
  votes: { up: "Hausse", down: "Baisse", same: "Stable", missing: "Introuvable" },
  voteFailed: "Vote non enregistré. Réessayez.",
  suggestTitle: "Il manque un produit ?",
  suggestIntro: "Proposez-le dans son rayon. Il sera relu avant d'être ajouté à la liste.",
  suggestName: "Nom du produit",
  suggestCategory: "Rayon",
  suggestSend: "Proposer",
  suggestSending: "Envoi…",
  suggestDone: "Merci, votre proposition est enregistrée.",
  suggestInvalid: "Écrivez un nom de 2 à 60 lettres.",
  footer:
    "Prix et titres publiés par les sources citées. Les votes sont des avis de lecteurs, pas des relevés. Ni prévision, ni conseil.",
};

const EN: MarketText = {
  title: "Everyday prices",
  intro:
    "What is rising, falling or missing in Tunisia: published prices, press articles and readers' votes.",
  updated: (day) => `News collected on ${day}`,
  sample: "Sample data (SAMPLE): these prices and headlines are made up.",
  loading: "Loading prices…",
  retry: "Try again",
  errors: {
    rate_limited: "Too many requests at once. Wait a minute.",
    network: "The Invesit server cannot be reached. Check your connection or that it is running.",
    bad_response: "Unexpected server response.",
    refused: "The server could not answer. Please try again.",
  },
  seasonUp: (from, to) => `They often rise between ${from} and ${to}`,
  seasonDown: (from, to) => `They often fall between ${from} and ${to}`,
  seasonNote: (years) =>
    `Wholesale prices at Bir El Kassaa: same direction in every year observed (at least ${years}), median change. This is the past, not a forecast.`,
  seasonRow: (up, from, to) => `Often ${up ? "rises" : "falls"} between ${from} and ${to}`,
  newsTitle: "In the news",
  filterLabel: "Filter articles",
  filters: {
    all: "All",
    up: "Rises",
    down: "Falls",
    shortage: "Shortages",
    stable: "Stable",
    expected: "Announced",
  },
  tags: { up: "Rise", down: "Fall", shortage: "Shortage", stable: "Stable", info: "Info" },
  expectedTag: "announced",
  noNews: "No article of this kind in the last 60 days.",
  more: "Show more articles",
  newTab: "(new tab)",
  productsTitle: "Products, by aisle",
  productsIntro: "And in your shop? Vote: one vote per product, anonymous, counted for 30 days.",
  search: "Search for a product",
  categoryLabel: "Aisles",
  allCategories: "All",
  noProduct: (search) => `No product for “${search}”. You can suggest it below.`,
  wholesale: "wholesale",
  official: "official",
  noPrice: "No verified official price",
  overOneYear: "over one year",
  history: (from, to, low, high) => `Monthly prices, ${from} to ${to}: between ${low} and ${high}`,
  voteLabel: (product) => `Your view of the price: ${product}`,
  votes: { up: "Up", down: "Down", same: "Same", missing: "Not found" },
  voteFailed: "Vote not saved. Please try again.",
  suggestTitle: "Is a product missing?",
  suggestIntro: "Suggest it in its aisle. It is reviewed before it joins the list.",
  suggestName: "Product name",
  suggestCategory: "Aisle",
  suggestSend: "Suggest",
  suggestSending: "Sending…",
  suggestDone: "Thank you, your suggestion is saved.",
  suggestInvalid: "Write a name of 2 to 60 letters.",
  footer:
    "Prices and headlines published by the sources cited. Votes are readers' opinions, not measurements. Not a forecast, not advice.",
};

export const MARKET_TEXT: Readonly<Record<Language, MarketText>> = { fr: FR, en: EN };
