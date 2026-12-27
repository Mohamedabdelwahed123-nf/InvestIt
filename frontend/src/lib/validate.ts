/**
 * Deep shape check of the `answer` event before it reaches the UI.
 *
 * Everything the result components format or look up is checked here: money, percents and rates
 * must be decimal strings (the formatter throws otherwise), categories, purposes, profiles and
 * outcome labels must be known values, and the disclaimer must not be empty. A payload that
 * fails becomes a readable `bad_response` error instead of a crash during render.
 */

import { CATEGORY_ORDER, PROFILES, type AnswerPayload } from "./types";

type Json = Record<string, unknown>;

const DECIMAL = /^-?\d+(\.\d+)?$/;
const PURPOSES = ["emergency", "investment"];
const OUTCOME_LABELS = ["bad", "average", "good"];
const LANGUAGES = ["fr", "en"];
const KINDS = ["plans", "market"];

export const isObject = (v: unknown): v is Json =>
  typeof v === "object" && v !== null && !Array.isArray(v);
export const isString = (v: unknown): v is string => typeof v === "string";
export const isDecimal = (v: unknown): boolean => isString(v) && DECIMAL.test(v);
export const isNumber = (v: unknown): boolean => typeof v === "number" && Number.isFinite(v);
export const isOneOf = (v: unknown, allowed: readonly string[]): boolean =>
  isString(v) && allowed.includes(v);
export const isListOf = (v: unknown, check: (item: unknown) => boolean): boolean =>
  Array.isArray(v) && v.every(check);
/** Only http(s) addresses may become a link: `javascript:` and the like are refused. */
export const isWebUrl = (v: unknown): boolean =>
  isString(v) && /^https?:\/\//i.test(v) && URL.canParse(v);

function isAllocation(v: unknown): boolean {
  return (
    isObject(v) &&
    isOneOf(v.category, CATEGORY_ORDER) &&
    isOneOf(v.purpose, PURPOSES) &&
    isDecimal(v.percent) &&
    isDecimal(v.amount_tnd)
  );
}

function isPlan(v: unknown, profile: string): boolean {
  return (
    isObject(v) &&
    v.profile === profile &&
    isDecimal(v.amount_tnd) &&
    isNumber(v.months) &&
    isDecimal(v.equity_exposure_percent) &&
    isListOf(v.allocations, isAllocation) &&
    isListOf(v.notes, isString)
  );
}

function isOutcome(v: unknown): boolean {
  return (
    isObject(v) &&
    isOneOf(v.label, OUTCOME_LABELS) &&
    isNumber(v.percentile) &&
    isDecimal(v.final_value_tnd) &&
    isDecimal(v.gain_tnd) &&
    isDecimal(v.return_rate)
  );
}

function isSimulation(v: unknown, profile: string): boolean {
  return (
    isObject(v) &&
    v.profile === profile &&
    isNumber(v.months) &&
    isNumber(v.window_count) &&
    isString(v.first_window_end) &&
    isString(v.last_window_end) &&
    isListOf(v.outcomes, isOutcome)
  );
}

function isPlans(v: unknown): boolean {
  return v === null || (isObject(v) && PROFILES.every((p) => isPlan(v[p], p)));
}

function isSimulations(v: unknown): boolean {
  if (v === null) return true;
  if (!isObject(v)) return false;
  return Object.entries(v).every(([key, sim]) => isOneOf(key, PROFILES) && isSimulation(sim, key));
}

const isCitation = (v: unknown): boolean =>
  isObject(v) && isString(v.document) && isNumber(v.page);

const isArticle = (v: unknown): boolean =>
  isObject(v) &&
  isString(v.title) &&
  isWebUrl(v.url) &&
  isString(v.source) &&
  isString(v.published);

export function isAnswerPayload(v: unknown): v is AnswerPayload {
  return (
    isObject(v) &&
    isOneOf(v.kind, KINDS) &&
    isString(v.answer) &&
    (v.links === undefined || isListOf(v.links, isArticle)) &&
    isOneOf(v.language, LANGUAGES) &&
    isString(v.disclaimer) &&
    v.disclaimer.trim() !== "" &&
    isPlans(v.plans) &&
    isSimulations(v.simulations) &&
    (v.simulation_error === null || isString(v.simulation_error)) &&
    isListOf(v.data_sources, isString) &&
    isListOf(v.sources, isCitation)
  );
}
