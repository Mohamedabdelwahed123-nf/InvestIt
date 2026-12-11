import { describe, expect, it } from "vitest";

import { ANSWER_FIXTURE } from "./fixtures";
import { isAnswerPayload } from "./validate";

type Mutable = Record<string, unknown>;

/** Deep copy of the fixture with one change applied (the fixture itself is never touched). */
function variant(change: (answer: Mutable) => void): unknown {
  const copy = structuredClone(ANSWER_FIXTURE) as unknown as Mutable;
  change(copy);
  return copy;
}

const cautious = (a: Mutable) => (a.plans as Mutable).cautious as Mutable;
const firstAllocation = (a: Mutable) => (cautious(a).allocations as Mutable[])[0];
const firstOutcome = (a: Mutable) =>
  (((a.simulations as Mutable).cautious as Mutable).outcomes as Mutable[])[0];

describe("isAnswerPayload", () => {
  it("accepts a complete answer from the calculator", () => {
    expect(isAnswerPayload(ANSWER_FIXTURE)).toBe(true);
  });

  it("accepts an answer without plans or simulations", () => {
    expect(isAnswerPayload(variant((a) => ((a.plans = null), (a.simulations = null))))).toBe(true);
  });

  it.each([
    ["a non-decimal amount", (a: Mutable) => (firstAllocation(a).amount_tnd = "1 000")],
    ["a missing percent", (a: Mutable) => delete firstAllocation(a).percent],
    ["an unknown category", (a: Mutable) => (firstAllocation(a).category = "crypto")],
    ["an unknown purpose", (a: Mutable) => (firstAllocation(a).purpose = "fun")],
    ["a wrong plan profile", (a: Mutable) => (cautious(a).profile = "growth")],
    ["a float exposure", (a: Mutable) => (cautious(a).equity_exposure_percent = 12.5)],
    ["a missing growth plan", (a: Mutable) => delete (a.plans as Mutable).growth],
    ["an unknown simulation profile", (a: Mutable) => ((a.simulations as Mutable).bold = {})],
    ["an unknown outcome label", (a: Mutable) => (firstOutcome(a).label = "great")],
    ["a non-decimal final value", (a: Mutable) => (firstOutcome(a).final_value_tnd = "NaN")],
    ["a non-decimal return rate", (a: Mutable) => (firstOutcome(a).return_rate = "")],
    ["an empty disclaimer", (a: Mutable) => (a.disclaimer = "  ")],
    ["an unknown language", (a: Mutable) => (a.language = "de")],
    ["a non-string data source", (a: Mutable) => (a.data_sources = [1])],
    ["a citation without page", (a: Mutable) => (a.sources = [{ document: "x.pdf" }])],
  ])("rejects %s", (_label, change) => {
    expect(isAnswerPayload(variant(change))).toBe(false);
  });

  it("rejects values that are not objects", () => {
    expect(isAnswerPayload(null)).toBe(false);
    expect(isAnswerPayload([])).toBe(false);
    expect(isAnswerPayload("answer")).toBe(false);
  });
});
