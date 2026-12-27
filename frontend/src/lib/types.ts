/**
 * Wire types of the Invesit HTTP API (`POST /chat`, Server-Sent Events).
 *
 * Money, rates and percents arrive as decimal strings (never floats): the calculator owns
 * every number and the frontend only formats them.
 */

export type Profile = "cautious" | "growth";
export const PROFILES: readonly Profile[] = ["cautious", "growth"];

export type Category = "bond_sicav" | "national_bond" | "mixed_sicav" | "equity_sicav";
/** Safest to riskiest: the order of the allocation bar and its colour ramp. */
export const CATEGORY_ORDER: readonly Category[] = [
  "bond_sicav",
  "national_bond",
  "mixed_sicav",
  "equity_sicav",
];

export type Language = "fr" | "en";

export interface Allocation {
  readonly category: Category;
  readonly purpose: "emergency" | "investment";
  readonly percent: string;
  readonly amount_tnd: string;
}

export interface Plan {
  readonly profile: Profile;
  readonly amount_tnd: string;
  readonly months: number;
  readonly allocations: readonly Allocation[];
  readonly equity_exposure_percent: string;
  readonly notes: readonly string[];
}

export type OutcomeLabel = "bad" | "average" | "good";

export interface Outcome {
  readonly label: OutcomeLabel;
  readonly percentile: number;
  readonly final_value_tnd: string;
  readonly gain_tnd: string;
  readonly return_rate: string;
}

export interface Simulation {
  readonly profile: Profile;
  readonly months: number;
  readonly window_count: number;
  readonly first_window_end: string;
  readonly last_window_end: string;
  readonly outcomes: readonly Outcome[];
}

export interface Citation {
  readonly document: string;
  readonly page: number;
}

export interface ArticleLink {
  readonly title: string;
  readonly url: string;
  readonly source: string;
  /** Day, YYYY-MM-DD. */
  readonly published: string;
}

export interface AnswerPayload {
  /** "market": an everyday-price question, answered without plans. */
  readonly kind: "plans" | "market";
  readonly links?: readonly ArticleLink[];
  readonly answer: string;
  readonly language: Language;
  readonly plans: Readonly<Record<Profile, Plan>> | null;
  readonly simulations: Readonly<Partial<Record<Profile, Simulation>>> | null;
  readonly simulation_error: string | null;
  readonly data_sources: readonly string[];
  readonly sources: readonly Citation[];
  readonly disclaimer: string;
}

export interface QuestionPayload {
  readonly field: string;
  readonly question: string;
  readonly language: Language;
}

export interface ProgressPayload {
  readonly node: string;
  readonly step: string;
}

/** Stable client-side error codes: the backend's codes plus transport failures. */
export type ChatErrorCode =
  | "conflict"
  | "too_large"
  | "invalid_request"
  | "rate_limited"
  | "internal_error"
  | "network"
  | "bad_response"
  | "aborted";

export type TurnResult =
  | { readonly kind: "question"; readonly question: QuestionPayload }
  | { readonly kind: "answer"; readonly answer: AnswerPayload }
  | { readonly kind: "error"; readonly code: ChatErrorCode };
