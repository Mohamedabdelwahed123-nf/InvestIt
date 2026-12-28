/** What this copy of the site shows, chosen when it is built (see docs/DEPLOY.md). */

/** Off on a public site until IlBoursa or the exchange allows its prices to be shown. */
export const HAS_EXCHANGE = process.env.NEXT_PUBLIC_EXCHANGE_ENABLED !== "false";

/** Outside companies the API can send a conversation to, by LLM_PROVIDER value. */
const COMPANIES: Readonly<Record<string, string>> = {
  anthropic: "Anthropic",
  openai: "OpenAI",
  mistral: "Mistral AI",
  google: "Google",
};
const provider = process.env.NEXT_PUBLIC_LLM_PROVIDER || "ollama";

/** "off": no AI at all. "local": a model on our own server. Else the name of an outside company. */
export const AI = provider === "fake" ? "off" : (COMPANIES[provider] ?? "local");

/** Public address, for search engines and shared links. */
export const SITE_URL = process.env.NEXT_PUBLIC_SITE_URL || "http://localhost:3000";

/** Who publishes the site and how to write to them. Empty: nothing is shown. */
export const OWNER = process.env.NEXT_PUBLIC_OWNER ?? "";
export const CONTACT = process.env.NEXT_PUBLIC_CONTACT ?? "";
