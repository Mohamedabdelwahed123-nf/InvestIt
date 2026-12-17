import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { LANGUAGE_KEY } from "@/hooks/useLanguage";
import { ANSWER_FIXTURE } from "@/lib/fixtures";
import type { AnswerPayload } from "@/lib/types";

import { InvesitApp } from "./InvesitApp";

const plain = (s: string | null) => (s ?? "").replace(/[  ]/g, " ");

function sse(event: string, data: unknown): Response {
  const progress = `event: progress\ndata: ${JSON.stringify({ success: true, data: { node: "intake", step: "x" }, error: null })}\n\n`;
  const body = `${progress}event: ${event}\ndata: ${JSON.stringify({ success: true, data, error: null })}\n\n`;
  return new Response(body, { headers: { "Content-Type": "text/event-stream" } });
}

const QUESTION = { field: "months", question: "Combien de temps ?", language: "fr" };

function setup(...responses: Response[]) {
  const fetchImpl = vi.fn();
  responses.forEach((r) => fetchImpl.mockResolvedValueOnce(r));
  render(<InvesitApp apiUrl="http://api.test" fetchImpl={fetchImpl} />);
  return { fetchImpl, user: userEvent.setup() };
}

afterEach(() => window.localStorage.clear());

describe("InvesitApp", () => {
  it("starts in French with the how-it-works panel", () => {
    setup();
    expect(screen.getByRole("heading", { name: "Comment ça marche" })).toBeInTheDocument();
    expect(screen.getByText(/pas un conseil/)).toBeInTheDocument();
  });

  it("asks a question, then shows both plans, the chart, sources and the disclaimer last", async () => {
    const { user } = setup(sse("question", QUESTION), sse("answer", ANSWER_FIXTURE));

    await user.click(screen.getByRole("button", { name: "J'ai 1 000 TND" }));
    expect(await screen.findByText("Combien de temps ?")).toBeInTheDocument();

    await user.type(screen.getByRole("textbox"), "12 mois{Enter}");
    expect(await screen.findByRole("heading", { name: "Vos deux plans" })).toBeInTheDocument();
    // Keyboard focus comes back to the message box once the turn is over.
    expect(screen.getByRole("textbox")).toHaveFocus();

    const cautious = screen.getByRole("article", { name: "Prudent" });
    expect(plain(within(cautious).getByText(/^800,000/).textContent)).toBe("800,000 TND");
    expect(screen.getByRole("article", { name: "Croissance" })).toBeInTheDocument();
    expect(screen.getByText("Données d'exemple")).toBeInTheDocument();

    const table = screen.getByRole("table");
    expect(plain(table.textContent)).toContain("1 057,332 TND");
    expect(plain(table.textContent)).toContain("+5,73 %");
    expect(screen.getByText(/prospectus-bond-a\.pdf/)).toBeInTheDocument();

    const results = screen.getByRole("region", { name: "Vos deux plans" });
    expect(results.lastElementChild).toHaveTextContent(ANSWER_FIXTURE.disclaimer);
  });

  it("shows a tooltip when a chart point is focused", async () => {
    setup(sse("answer", ANSWER_FIXTURE));
    fireEvent.click(screen.getByRole("button", { name: "J'ai 1 000 TND" }));
    await screen.findByRole("heading", { name: "Vos deux plans" });

    const point = screen.getByLabelText(/Prudent, Mauvais/);
    fireEvent.focus(point);
    expect(plain(screen.getByRole("status").textContent)).toContain("Gain 57,332 TND");
    fireEvent.blur(point);
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
  });

  it("explains a missing simulation", async () => {
    const noSim: AnswerPayload = { ...ANSWER_FIXTURE, simulations: null, sources: [], data_sources: [] };
    setup(sse("answer", noSim));
    fireEvent.click(screen.getByRole("button", { name: "J'ai 1 000 TND" }));
    expect(await screen.findByText(/historique disponible est trop court/)).toBeInTheDocument();
    expect(screen.queryByText("Données d'exemple")).not.toBeInTheDocument();
  });

  it("shows a readable error when the server is down", async () => {
    const fetchImpl = vi.fn(async () => {
      throw new TypeError("Failed to fetch");
    });
    render(<InvesitApp apiUrl="http://api.test" fetchImpl={fetchImpl} />);
    fireEvent.click(screen.getByRole("button", { name: "J'ai 1 000 TND" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/injoignable/);
  });

  it("switches to English and remembers the choice", async () => {
    const { user } = setup();
    await user.click(screen.getByRole("button", { name: "English" }));
    expect(screen.getByRole("heading", { name: "How it works" })).toBeInTheDocument();
    expect(window.localStorage.getItem(LANGUAGE_KEY)).toBe("en");
    expect(document.documentElement.lang).toBe("en");
    await user.click(screen.getByRole("button", { name: "Français" }));
  });

  it("starts over with a new conversation", async () => {
    const { user } = setup(sse("question", QUESTION));
    await user.click(screen.getByRole("button", { name: "J'ai 1 000 TND" }));
    await screen.findByText("Combien de temps ?");
    await user.click(screen.getByRole("button", { name: "Nouvelle conversation" }));
    expect(screen.queryByText("Combien de temps ?")).not.toBeInTheDocument();
  });

  it("does not send an empty message", async () => {
    const { fetchImpl } = setup();
    fireEvent.submit(screen.getByRole("textbox").closest("form")!);
    expect(fetchImpl).not.toHaveBeenCalled();
  });
});
