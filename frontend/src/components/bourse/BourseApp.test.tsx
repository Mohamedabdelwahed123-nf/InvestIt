import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { Alert, Exchange, Order } from "@/lib/bourse";
import { detail, EXCHANGE_FIXTURE, portfolio, SESSION } from "@/lib/bourseFixtures";
import { ORDERS_KEY, savedAlerts, savedOrders } from "@/lib/wallet";

import { BourseApp } from "./BourseApp";

const plain = (s: string | null) => (s ?? "").replace(/\s/g, " ");
const json = (data: unknown) =>
  new Response(JSON.stringify({ success: true, data, error: null }), { status: 200 });
const refusal = (message: string) =>
  new Response(JSON.stringify({ success: false, error: { message } }), { status: 409 });

interface Server {
  readonly exchange?: Exchange;
  /** Reason given for every non-empty list of orders. */
  readonly refuse?: string;
}

function setup({ exchange = EXCHANGE_FIXTURE, refuse }: Server = {}) {
  const fetchImpl = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const body = init?.body ? JSON.parse(String(init.body)) : {};
    if (url.endsWith("/portfolio")) {
      const orders = body.orders as Order[];
      return refuse && orders.length ? refusal(refuse) : json(portfolio(orders));
    }
    if (url.endsWith("/alerts")) {
      const reached = { day: SESSION, value: "9.900" };
      const answers = (body.alerts as Alert[]).map((a) => ({ ticker: a.ticker, reached }));
      return json(answers);
    }
    if (url.includes("/news")) return json([]);
    const ticker = /stocks\/(\w+)/.exec(url)?.[1];
    if (ticker) return json(detail(exchange.stocks.find((s) => s.ticker === ticker)!));
    return json(exchange);
  });
  render(<BourseApp apiUrl="http://api.test" fetchImpl={fetchImpl} />);
  return { fetchImpl, user: userEvent.setup() };
}

const share = () => screen.findByRole("region", { name: "Société Alpha" });

afterEach(() => window.localStorage.clear());

describe("the exchange page", () => {
  it("shows the session, its moves and the first share", async () => {
    setup();
    const index = await screen.findByRole("region", { name: /Tunindex/ });
    expect(plain(index.textContent)).toContain("+42,2 % sur un an");
    expect(screen.getByText(/cours sont fictifs/)).toBeInTheDocument();
    expect(screen.getByText("Aucune sur cette séance.")).toBeInTheDocument();
    const alpha = await share();
    expect(await within(alpha).findByText(/20 fonds obligataires/)).toBeInTheDocument();
    expect(plain(alpha.textContent)).toContain("900,000 TND dans cette action");
    expect(within(alpha).getByRole("link", { name: /Alpha publie/ })).toBeInTheDocument();
  });

  it("finds a share without its accents and opens it", async () => {
    const { user } = setup();
    await user.type(await screen.findByRole("searchbox"), "beta");
    const table = screen.getByRole("table");
    expect(within(table).getAllByRole("row")).toHaveLength(2);
    expect(table).toHaveTextContent(/dernier échange le/);
    await user.click(within(table).getByRole("button", { name: "Bêta" }));
    expect(screen.getByRole("region", { name: "Bêta" })).toHaveFocus();
  });

  it("reads the day under the pointer", async () => {
    setup();
    const chart = await screen.findByRole("img", { name: /Tunindex, du/ });
    vi.spyOn(chart, "getBoundingClientRect").mockReturnValue({ left: 0, width: 640 } as DOMRect);
    const caption = () => plain(chart.closest("figure")!.querySelector("figcaption")!.textContent);
    expect(caption()).toContain("19 056,66");
    fireEvent.pointerMove(chart, { clientX: 1 });
    expect(caption()).toContain("13 400");
    fireEvent.pointerLeave(chart);
    expect(caption()).toContain("19 056,66");
  });

  it("says what to do when nothing was downloaded, in both languages", async () => {
    const empty = { ...EXCHANGE_FIXTURE, session: null, index: null, stocks: [], up: [] };
    const { user } = setup({ exchange: empty });
    expect(await screen.findByText(/make bourse/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /EN|English/ }));
    expect(screen.getByRole("heading", { name: "Tunis stock exchange" })).toBeInTheDocument();
    expect(screen.getByText(/not investment advice/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /FR|Français/ })); // kept in memory between tests
  });

  it("offers to try again after a failure", async () => {
    const fetchImpl = vi.fn().mockRejectedValue(new TypeError());
    render(<BourseApp apiUrl="http://api.test" fetchImpl={fetchImpl} />);
    expect(await screen.findByRole("alert")).toHaveTextContent(/injoignable/);
    const calls = fetchImpl.mock.calls.length;
    await userEvent.click(screen.getByRole("button", { name: "Réessayer" }));
    await waitFor(() => expect(fetchImpl.mock.calls.length).toBe(2 * calls));
  });
});

describe("pretend orders", () => {
  it("shows the exact cost before keeping an order, then can start over", async () => {
    const { user } = setup();
    const alpha = await share();
    await user.type(within(alpha).getByLabelText("Nombre d'actions"), "100");
    await user.click(within(alpha).getByRole("button", { name: "Voir le coût" }));
    const confirm = await within(alpha).findByRole("button", { name: "Confirmer l'ordre" });
    expect(plain(alpha.textContent)).toContain("Total payé1 262,500 TND");
    expect(savedOrders()).toEqual([]);
    await user.click(confirm);
    expect(savedOrders()).toEqual([{ ticker: "AAA", side: "buy", quantity: 100, day: SESSION }]);
    const wallet = screen.getByRole("region", { name: "Votre portefeuille fictif" });
    expect(wallet).toHaveTextContent("100 × Société Alpha");

    await user.click(within(wallet).getByRole("button", { name: "Tout recommencer" }));
    expect(savedOrders()).toHaveLength(1);
    await user.click(within(wallet).getByRole("button", { name: "Oui, effacer" }));
    await waitFor(() => expect(savedOrders()).toEqual([]));
  });

  it.each(["0", "1,5", "-3", "abc", "1000001"])("refuses %s shares", async (typed) => {
    const { user, fetchImpl } = setup();
    const alpha = await share();
    await user.type(within(alpha).getByLabelText("Nombre d'actions"), `${typed}{Enter}`);
    expect(within(alpha).getByText(/Entrez un nombre entier/)).toBeInTheDocument();
    const computed = fetchImpl.mock.calls.filter(([url]) => String(url).endsWith("/portfolio"));
    expect(computed).toHaveLength(1); // the empty one, when the page opened
  });

  it("explains why the server refused an order", async () => {
    const { user } = setup({ refuse: "not_enough_cash" });
    const alpha = await share();
    await user.type(within(alpha).getByLabelText("Nombre d'actions"), "9999{Enter}");
    expect(await within(alpha).findByText(/Pas assez d'argent fictif/)).toBeInTheDocument();
    expect(savedOrders()).toEqual([]);
  });

  it("warns when a held share jumped after the order", async () => {
    const stocks = EXCHANGE_FIXTURE.stocks.map((s) => ({ ...s, jump_day: SESSION }));
    const order = { ticker: "AAA", side: "buy", quantity: 1, day: "2026-12-01" };
    window.localStorage.setItem(ORDERS_KEY, JSON.stringify([order]));
    setup({ exchange: { ...EXCHANGE_FIXTURE, stocks } });
    const wallet = await screen.findByRole("region", { name: "Votre portefeuille fictif" });
    expect(wallet).toHaveTextContent(/sauté de plus de 25 %/);
  });

  it("offers a way out when saved orders can no longer be computed", async () => {
    const order = { ticker: "OLD", side: "buy", quantity: 1, day: "2020-01-02" };
    window.localStorage.setItem(ORDERS_KEY, JSON.stringify([order]));
    setup({ refuse: "no_quote" });
    expect(await screen.findByText(/ne peuvent plus être recalculés/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Tout recommencer" })).toBeInTheDocument();
  });
});

describe("price alerts", () => {
  it("creates an alert, marks it reached and removes it", async () => {
    const { user } = setup();
    const alpha = await share();
    const price = within(alpha).getByLabelText("Cours en dinars");
    await user.type(price, "0,0{Enter}");
    expect(within(alpha).getByText(/cours positif/)).toBeInTheDocument();
    await user.clear(price);
    await user.type(price, "10,5{Enter}");
    const alerts = await screen.findByRole("region", { name: "Vos alertes" });
    expect(alerts).toHaveTextContent(/atteint : 9,900/);
    expect(savedAlerts()).toEqual([
      { ticker: "AAA", side: "below", price: "10.5", since: SESSION },
    ]);
    await user.click(within(alerts).getByRole("button", { name: /Supprimer/ }));
    await waitFor(() => expect(savedAlerts()).toEqual([]));
  });
});
