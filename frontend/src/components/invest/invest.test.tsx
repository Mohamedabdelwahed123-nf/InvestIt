import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { InvesitApp } from "@/components/InvesitApp";
import type { IndexCurve, Past, PastRequest } from "@/lib/bourse";
import { ANSWER_FIXTURE } from "@/lib/fixtures";
import { CURVE_FIXTURE, PAST_FIXTURE } from "@/lib/investFixtures";
import { formatDuration } from "@/lib/investText";
import { START_STEPS } from "@/lib/startSteps";

const plain = (s: string | null) => (s ?? "").replace(/[\u00a0\u202f]/g, " ");
const json = (data: unknown, status = 200) =>
  new Response(JSON.stringify({ success: status === 200, data, error: null }), {
    status,
    headers: { "Content-Type": "application/json" },
  });

function setup(past: Past | number = PAST_FIXTURE, curve: IndexCurve | null = CURVE_FIXTURE) {
  const asked: PastRequest[] = [];
  const dataFetch = vi.fn(async (url: RequestInfo | URL, init?: RequestInit) => {
    if (String(url).endsWith("/bourse/index")) return curve ? json(curve) : json(null, 500);
    asked.push(JSON.parse(String(init?.body)));
    return typeof past === "number" ? json(null, past) : json(past);
  });
  const body = `event: answer\ndata: ${JSON.stringify({ success: true, data: ANSWER_FIXTURE, error: null })}\n\n`;
  const chat = async () => new Response(body, { headers: { "Content-Type": "text/event-stream" } });
  render(<InvesitApp apiUrl="http://api.test" fetchImpl={chat} dataFetch={dataFetch} />);
  return { asked, user: userEvent.setup() };
}

const region = (name: RegExp) => screen.getByRole("region", { name });
const gains = () => region(/D'où viennent les gains/);
const monthly = () => region(/chaque mois/);

describe("the Investir page", () => {
  it("shows an example before the conversation, and says it is one", async () => {
    const { asked } = setup();
    expect(await within(gains()).findByText(/C'est un exemple/)).toBeInTheDocument();
    expect(asked).toContainEqual({ amount: "1000", months: 12, every_month: false });
    const text = plain(gains().textContent);
    expect(text).toContain("+115,585 TND");
    expect(text).toContain("-62,006 TND");
    expect(text).toContain("-21,156 TND");
  });

  it("puts the exchange beside the two plans, its worst period and losses included", async () => {
    const { asked, user } = setup();
    await user.click(screen.getByRole("button", { name: "J'ai 1 000 TND" }));
    const block = await screen.findByRole("article", { name: "Bourse de Tunis" });
    await waitFor(() => expect(plain(block.textContent)).toContain("851,961 TND"));
    const text = plain(block.textContent);
    expect(text).toContain("523 périodes sur 2 305 ont fini en dessous");
    expect(text).toContain("Plus forte chute : -27,46 %");
    expect(text).toContain("dividendes compris, frais non compris");
    expect(within(gains()).queryByText(/C'est un exemple/)).not.toBeInTheDocument();
    const plan = ANSWER_FIXTURE.plans!.cautious;
    expect(asked).toContainEqual({
      amount: plan.amount_tnd,
      months: plan.months,
      every_month: false,
    });
    expect(screen.getByRole("link", { name: /Voir vos deux plans/ })).toHaveAttribute(
      "href",
      "#plans",
    );
  });

  it("asks again when the monthly payment or the duration changes", async () => {
    const { asked, user } = setup();
    await within(monthly()).findByText("Total versé");
    const amount = within(monthly()).getByLabelText(/Versement par mois/);
    await user.clear(amount);
    expect(within(monthly()).getByText(/entre 1 et/)).toBeInTheDocument();
    expect(amount).toBeInvalid();
    await user.type(amount, "250");
    await user.click(within(monthly()).getByRole("radio", { name: "3 ans" }));
    await waitFor(() =>
      expect(asked).toContainEqual({ amount: "250", months: 36, every_month: true }),
    );
    // One request after the typing pause, not one per key.
    expect(asked.filter((r) => r.every_month && r.amount !== "100")).toHaveLength(1);
    for (const name of [/Fonds obligataires/, /mêmes jours/, /tout l'historique/]) {
      expect(within(monthly()).getByRole("region", { name })).toBeInTheDocument();
    }
  });

  it.each([
    ["too_short", /historique de la bourse est trop court/],
    ["no_data", /pas encore téléchargés/],
    ["mixed_data", /jamais mélangés/],
  ] as const)("explains %s instead of showing figures", async (reason, message) => {
    setup({ ...PAST_FIXTURE, reason, paid_in: null, rows: [], fees: null, fall: null });
    expect(await within(gains()).findByText(message)).toBeInTheDocument();
    expect(gains()).not.toHaveTextContent("TND");
  });

  it("offers a retry after an error", async () => {
    const { asked, user } = setup(429);
    expect(await within(gains()).findByText(/Trop de demandes/)).toBeInTheDocument();
    const before = asked.length;
    await user.click(within(gains()).getByRole("button", { name: "Réessayer" }));
    await waitFor(() => expect(asked.length).toBeGreaterThan(before));
  });

  it("draws the index behind the page and says what the line is", async () => {
    setup();
    const backdrop = await screen.findByTestId("index-backdrop");
    expect(backdrop).toHaveAttribute("aria-hidden", "true");
    const line = backdrop.querySelectorAll("path")[1].getAttribute("d")!;
    expect(line).toMatch(/^M0\.0 500\.0L.*L1000\.0 0\.0$/);
    expect(screen.getByText(/La ligne en fond de page est le Tunindex/)).toBeInTheDocument();
  });

  it("labels a made-up index as an example, and does without one", async () => {
    setup(PAST_FIXTURE, { ...CURVE_FIXTURE, source: "SAMPLE" });
    expect(await screen.findByText(/exemple fictif \(SAMPLE\)/)).toBeInTheDocument();
  });

  it("keeps working when the index cannot be read", async () => {
    setup(PAST_FIXTURE, null);
    await within(gains()).findByText(/C'est un exemple/);
    await act(async () => {});
    expect(screen.queryByTestId("index-backdrop")).not.toBeInTheDocument();
  });

  it("gives an official https source for every step, in both languages", () => {
    expect(START_STEPS.fr).toHaveLength(START_STEPS.en.length);
    START_STEPS.fr.forEach((step, i) => {
      const urls = step.sources.map((s) => s.url);
      expect(urls.length).toBeGreaterThan(0);
      expect(START_STEPS.en[i].sources.map((s) => s.url)).toEqual(urls);
      urls.forEach((u) => expect(u).toMatch(/^https:\/\/(www\.cmf\.tn|tunis-stockexchange\.com)\//));
    });
  });

  it("writes durations in plain words", () => {
    expect([1, 12, 18, 36].map((m) => formatDuration(m, "fr"))).toEqual([
      "1 mois",
      "1 an",
      "18 mois",
      "3 ans",
    ]);
    expect([1, 12, 18, 36].map((m) => formatDuration(m, "en"))).toEqual([
      "1 month",
      "1 year",
      "18 months",
      "3 years",
    ]);
  });
});
