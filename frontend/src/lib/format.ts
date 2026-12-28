/**
 * Display formatting for calculator numbers.
 *
 * The calculator sends exact decimal strings. We never do arithmetic on money here: values are
 * formatted from their string form (Intl.NumberFormat accepts decimal strings exactly), and the
 * only float conversion is `toChartNumber`, used for drawing positions, never for display.
 */

import type { Language } from "./types";

const DECIMAL = /^-?\d+(\.\d+)?$/;
const LOCALES: Record<Language, string> = { fr: "fr-FR", en: "en-US" };
const PERCENT_SUFFIX: Record<Language, string> = { fr: " %", en: "%" };
const TND_DECIMALS = 3;
const RATE_DECIMALS = 2;
const SHARE_DECIMALS = 1;

function assertDecimal(value: string): void {
  if (!DECIMAL.test(value)) {
    throw new Error(`not a decimal string: ${JSON.stringify(value)}`);
  }
}

/** Multiply a decimal string by 10^places by moving the point (exact, no floats). */
export function shiftDecimal(value: string, places: number): string {
  assertDecimal(value);
  const negative = value.startsWith("-");
  const [intPart, fracPart = ""] = (negative ? value.slice(1) : value).split(".");
  const padded = fracPart.padEnd(places, "0");
  const whole = (intPart + padded.slice(0, places)).replace(/^0+(?=\d)/, "");
  const rest = padded.slice(places).replace(/0+$/, "");
  const shifted = rest ? `${whole}.${rest}` : whole;
  return negative && /[1-9]/.test(shifted) ? `-${shifted}` : shifted;
}

function format(value: string, language: Language, options: Intl.NumberFormatOptions): string {
  assertDecimal(value);
  // Decimal strings are formatted exactly (Intl.NumberFormat v3); no float rounding.
  const exact = value as Intl.StringNumericLiteral;
  return new Intl.NumberFormat(LOCALES[language], options).format(exact);
}

/** "1057.332" → "1 057,332 TND" (fr) / "1,057.332 TND" (en). */
export function formatTnd(value: string, language: Language): string {
  const amount = format(value, language, {
    minimumFractionDigits: TND_DECIMALS,
    maximumFractionDigits: TND_DECIMALS,
  });
  return `${amount} TND`;
}

/** "115.585" → "+115,585 TND": a gain or a loss always has its sign. */
export function formatSignedTnd(value: string, language: Language): string {
  const amount = format(value, language, {
    minimumFractionDigits: TND_DECIMALS,
    maximumFractionDigits: TND_DECIMALS,
    signDisplay: "exceptZero",
  });
  return `${amount} TND`;
}

/** A return fraction ("0.057332") as a signed percent: "+5.73%". */
export function formatRate(value: string, language: Language): string {
  const percent = format(shiftDecimal(value, 2), language, {
    maximumFractionDigits: RATE_DECIMALS,
    signDisplay: "exceptZero",
  });
  return `${percent}${PERCENT_SUFFIX[language]}`;
}

/** An allocation share already in percent ("67.5") → "67.5%". */
export function formatPercent(value: string, language: Language): string {
  const percent = format(value, language, { maximumFractionDigits: SHARE_DECIMALS });
  return `${percent}${PERCENT_SUFFIX[language]}`;
}

/** A change already in percent ("-22.5") with its sign: "-22,5 %". */
export function formatSignedPercent(value: string, language: Language): string {
  const percent = format(value, language, {
    maximumFractionDigits: SHARE_DECIMALS,
    signDisplay: "exceptZero",
  });
  return `${percent}${PERCENT_SUFFIX[language]}`;
}

function formatDate(iso: string, language: Language, options: Intl.DateTimeFormatOptions): string {
  const date = new Date(`${iso}T00:00:00Z`);
  // A well-formed but impossible date ("2026-13-45") must not break the page.
  if (Number.isNaN(date.getTime())) return iso;
  return new Intl.DateTimeFormat(LOCALES[language], { ...options, timeZone: "UTC" }).format(date);
}

/** "2026-12-17" → "17 décembre 2026". */
export const formatDay = (day: string, language: Language): string =>
  formatDate(day, language, { day: "numeric", month: "long", year: "numeric" });

/** "2026-07" → "juillet 2026". */
export const formatPeriod = (period: string, language: Language): string =>
  formatDate(`${period}-01`, language, { month: "long", year: "numeric" });

/** 12 → "décembre". */
export const formatMonth = (month: number, language: Language): string =>
  formatDate(`2000-${String(month).padStart(2, "0")}-01`, language, { month: "long" });

/** Float for chart geometry only. Never display the result. */
export function toChartNumber(value: string): number {
  assertDecimal(value);
  return Number(value);
}

/** An index level: "19056.66" → "19 056,66". */
export const formatNumber = (value: string, language: Language): string =>
  format(value, language, { maximumFractionDigits: RATE_DECIMALS });
