import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { Market, NewsItem } from "@/lib/market";
import { MARKET_ANSWER, MARKET_FIXTURE, newsItem } from "@/lib/marketFixtures";

import { InvesitApp } from "../InvesitApp";
import { MarketApp } from "./MarketApp";

const plain = (s: string | null) => (s ?? "").replace(/\s/g, " ");
const json = (data: unknown, status = 200) =>
  new Response(JSON.stringify({ success: true, data, error: null }), { status });

const NEWS = [
  newsItem(1, { title: "Les tomates augmentent" }),
  newsItem(2, { title: "Baisse des oignons", direction: "down" }),
  newsItem(3, { title: "Le lait va augmenter", expected: true }),
  newsItem(4, { title: "أسعار الخضر", language: "ar", direction: "info" }),
];

interface Server {
  readonly market?: Market;
  readonly news?: readonly NewsItem[];
  readonly post?: () => Response;
}

function setup({ market = MARKET_FIXTURE, news = NEWS, post }: Server = {}) {
  const fetchImpl = vi.fn(async (url: RequestInfo | URL, init?: RequestInit) => {
    if (init?.method === "POST") return post!();
    return json(String(url).includes("/news") ? news : market);
  });
  render(<MarketApp apiUrl="http://api.test" fetchImpl={fetchImpl} />);
  return { fetchImpl, user: userEvent.setup() };
}

afterEach(() => window.localStorage.clear());

describe("MarketApp", () => {
  it("leads with the season, then the news and the products by aisle", async () => {
    const { user } = setup();
    expect(screen.getByRole("status")).toHaveTextContent("Chargement");
    const season = await screen.findByRole("region", { name: /montent souvent entre décembre/ });
    expect(plain(season.textContent)).toContain("Tomates+24,4 %");
    expect(screen.getByRole("region", { name: /baissent souvent/ })).toHaveTextContent("Oignons");
    expect(screen.getByText(/pas une prévision/)).toBeInTheDocument();
    expect(screen.getByText(/fictifs/)).toBeInTheDocument();

    const aisle = screen.getByRole("region", { name: "Légumes" });
    expect(plain(aisle.textContent)).toContain("1,500 TND / kg");
    expect(plain(aisle.textContent)).toContain("+50 % sur un an");
    expect(within(aisle).getAllByRole("img", { name: /juillet 2025 à juillet 2026/ })).toHaveLength(2);
    expect(screen.queryByRole("region", { name: "Produits laitiers" })).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Tous" }));
    expect(screen.getByRole("region", { name: "Produits laitiers" })).toHaveTextContent(
      "Pas de prix officiel vérifié",
    );
    expect(screen.getByRole("link", { name: "Prix du quotidien" })).toHaveAttribute(
      "aria-current",
      "page",
    );
  });

  it("filters headlines and opens them safely", async () => {
    const { user } = setup();
    const news = await screen.findByRole("region", { name: "Dans l'actualité" });
    const arabic = within(news).getByRole("link", { name: /أسعار الخضر/ });
    expect(arabic).toHaveAttribute("dir", "rtl");
    expect(arabic).toHaveAttribute("rel", "noopener noreferrer");

    await user.click(within(news).getByRole("button", { name: /Annoncé/ }));
    expect(within(news).getAllByRole("link")).toHaveLength(1);
    expect(news).toHaveTextContent("Hausse, annoncé");
    await user.click(within(news).getByRole("button", { name: /Pénuries/ }));
    expect(news).toHaveTextContent("Aucun article de ce type");
  });

  it("shows more headlines on demand", async () => {
    const news = Array.from({ length: 10 }, (_, i) => newsItem(i));
    const { user } = setup({ news });
    const region = await screen.findByRole("region", { name: "Dans l'actualité" });
    expect(within(region).getAllByRole("link")).toHaveLength(8);
    await user.click(within(region).getByRole("button", { name: "Voir plus d'articles" }));
    expect(within(region).getAllByRole("link")).toHaveLength(10);
  });

  it("finds a product by search or by aisle", async () => {
    const { user } = setup();
    await user.click(await screen.findByRole("button", { name: "Produits laitiers" }));
    expect(screen.queryByRole("heading", { name: "Tomates" })).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Légumes" }));
    expect(screen.queryByRole("heading", { name: "Lait demi-écrémé" })).not.toBeInTheDocument();
    await user.type(screen.getByRole("searchbox"), "ecreme");
    expect(screen.getByRole("heading", { name: "Lait demi-écrémé" })).toBeInTheDocument();
    await user.type(screen.getByRole("searchbox"), "zzz");
    expect(screen.getByText(/Aucun produit pour/)).toBeInTheDocument();
  });

  it("saves a vote, shows the new count and remembers the choice", async () => {
    const { user, fetchImpl } = setup({
      post: () => json({ up: 0, down: 0, same: 0, missing: 1 }),
    });
    await user.click(await screen.findByRole("button", { name: "Produits laitiers" }));
    const votes = screen.getByRole("group", { name: /Lait/ });
    await user.click(within(votes).getByRole("button", { name: "Introuvable 0" }));
    const voted = await within(votes).findByRole("button", { name: "Introuvable 1" });
    expect(voted).toHaveAttribute("aria-pressed", "true");
    const body = JSON.parse(String(fetchImpl.mock.lastCall?.[1]?.body));
    expect(body).toMatchObject({ product_id: "milk", vote: "missing" });
  });

  it("says when a vote was not saved", async () => {
    const { user } = setup({ post: () => json(null, 429) });
    await user.click(await screen.findByRole("button", { name: "Produits laitiers" }));
    const votes = screen.getByRole("group", { name: /Lait/ });
    await user.click(within(votes).getByRole("button", { name: /Hausse/ }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Vote non enregistré");
    expect(within(votes).getByRole("button", { name: "Hausse 0" })).toHaveAttribute(
      "aria-pressed",
      "false",
    );
  });

  it("sends a missing product, after checking its name", async () => {
    const post = vi.fn(() => json({ name: "Miel", category: "dairy" }));
    const { user } = setup({ post });
    const name = await screen.findByRole("textbox", { name: "Nom du produit" });
    const send = screen.getByRole("button", { name: "Proposer" });
    await user.type(name, "<b>");
    await user.click(send);
    expect(screen.getByText(/2 à 60 lettres/)).toBeInTheDocument();
    expect(post).not.toHaveBeenCalled();

    await user.clear(name);
    await user.type(name, "Miel");
    await user.selectOptions(screen.getByRole("combobox"), "dairy");
    await user.click(send);
    expect(await screen.findByText(/Merci/)).toBeInTheDocument();
    expect(name).toHaveValue("");
  });

  it("keeps the typed name when the suggestion fails", async () => {
    const { user } = setup({ post: () => json(null, 500) });
    const name = await screen.findByRole("textbox", { name: "Nom du produit" });
    await user.type(name, "Miel{Enter}");
    expect(await screen.findByText(/n'a pas pu répondre/)).toBeInTheDocument();
    expect(name).toHaveValue("Miel");
  });

  it("explains a failure and tries again", async () => {
    const fetchImpl = vi.fn(async (url: RequestInfo | URL) =>
      json(String(url).includes("/news") ? NEWS : MARKET_FIXTURE),
    );
    fetchImpl.mockRejectedValueOnce(new TypeError("offline"));
    render(<MarketApp apiUrl="http://api.test" fetchImpl={fetchImpl} />);
    expect(await screen.findByRole("alert")).toHaveTextContent("injoignable");
    await userEvent.click(screen.getByRole("button", { name: "Réessayer" }));
    expect(await screen.findByRole("region", { name: "Légumes" })).toBeInTheDocument();
  });

  it("works without any season and in English", async () => {
    const products = MARKET_FIXTURE.products.map((p) => ({ ...p, season: null }));
    const { user } = setup({ market: { ...MARKET_FIXTURE, products } });
    await screen.findByRole("region", { name: "Légumes" });
    expect(screen.queryByText(/souvent entre/)).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "English" }));
    expect(screen.getByRole("heading", { level: 1, name: "Everyday prices" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Français" }));
  });
});

describe("price question in the chat", () => {
  it("shows the articles in the conversation and no plans", async () => {
    const event = `event: answer\ndata: ${JSON.stringify({ success: true, data: MARKET_ANSWER, error: null })}\n\n`;
    const fetchImpl = vi.fn(
      async () => new Response(event, { headers: { "Content-Type": "text/event-stream" } }),
    );
    render(<InvesitApp apiUrl="http://api.test" fetchImpl={fetchImpl} />);
    await userEvent.click(screen.getByRole("button", { name: /vont augmenter/ }));
    const link = await screen.findByRole("link", { name: "غلاء الأسعار" });
    expect(link).toHaveAttribute("lang", "ar");
    await waitFor(() => expect(screen.getByText(/1,500 DT/)).toBeInTheDocument());
    expect(screen.queryByRole("heading", { name: "Vos deux plans" })).not.toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Comment ça marche" })).toBeInTheDocument();
  });
});
