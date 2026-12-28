import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

/** The switches are read when the site is built: load the modules again with other values. */
async function withSettings(env: Readonly<Record<string, string>>) {
  Object.entries(env).forEach(([name, value]) => vi.stubEnv(name, value));
  vi.resetModules();
  const { InvesitApp } = await import("./InvesitApp");
  const { PrivacyPage } = await import("./PrivacyPage");
  return { InvesitApp, PrivacyPage };
}

const PUBLIC = { NEXT_PUBLIC_EXCHANGE_ENABLED: "false", NEXT_PUBLIC_LLM_PROVIDER: "fake" };

beforeEach(() => window.localStorage.clear());
afterEach(() => {
  cleanup();
  vi.unstubAllEnvs();
});

describe("a public site without the exchange and without AI", () => {
  it("never asks for exchange prices nor shows a figure from them", async () => {
    const { InvesitApp } = await withSettings(PUBLIC);
    const dataFetch = vi.fn();
    render(<InvesitApp apiUrl="/api" dataFetch={dataFetch} />);

    expect(screen.queryByRole("link", { name: "Bourse" })).not.toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: /mois/i })).not.toBeInTheDocument();
    expect(screen.getByText(/verse à ses actionnaires/)).toBeInTheDocument();
    expect(dataFetch).not.toHaveBeenCalled();
  });

  it("does not claim that AI agents debate", async () => {
    const { InvesitApp } = await withSettings(PUBLIC);
    render(<InvesitApp apiUrl="/api" />);

    expect(screen.queryByText(/agents IA discutent/)).not.toBeInTheDocument();
    expect(screen.queryByText(/Deux agents débattent/)).not.toBeInTheDocument();
    expect(screen.getByText(/écrite sans IA/)).toBeInTheDocument();
  });
});

describe("privacy page", () => {
  it.each([
    ["fake", /répond sans IA/],
    ["ollama", /notre propre serveur/],
    ["mistral", /envoyés à Mistral AI/],
  ])("with %s says where the messages go", async (provider, sentence) => {
    const { PrivacyPage } = await withSettings({ NEXT_PUBLIC_LLM_PROVIDER: provider });
    render(<PrivacyPage />);
    expect(screen.getByText(sentence)).toBeInTheDocument();
  });

  it("shows the publisher only when one is given, in both languages", async () => {
    const empty = await withSettings({ NEXT_PUBLIC_OWNER: "", NEXT_PUBLIC_CONTACT: "" });
    const { unmount } = render(<empty.PrivacyPage />);
    expect(screen.queryByRole("heading", { name: "Éditeur du site" })).not.toBeInTheDocument();
    unmount();

    const { PrivacyPage } = await withSettings({
      NEXT_PUBLIC_OWNER: "Someone",
      NEXT_PUBLIC_CONTACT: "contact@example.com",
    });
    render(<PrivacyPage />);
    await userEvent.click(screen.getByRole("button", { name: "English" }));
    expect(screen.getByRole("heading", { name: "Publisher" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "contact@example.com" })).toHaveAttribute(
      "href",
      "mailto:contact@example.com",
    );
  });
});
