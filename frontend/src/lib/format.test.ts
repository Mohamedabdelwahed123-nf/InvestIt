import { describe, expect, it } from "vitest";

import { formatPercent, formatRate, formatTnd, shiftDecimal, toChartNumber } from "./format";

// Intl uses narrow no-break spaces in French; normalise them so the assertions stay readable.
const plain = (s: string) => s.replace(/[  ]/g, " ");

describe("shiftDecimal", () => {
  it("moves the decimal point right without floating-point error", () => {
    expect(shiftDecimal("0.057332", 2)).toBe("5.7332");
    expect(shiftDecimal("0.1", 2)).toBe("10");
    expect(shiftDecimal("-0.027780", 2)).toBe("-2.778");
    expect(shiftDecimal("1.5", 3)).toBe("1500");
  });

  it("refuses anything that is not a plain decimal string", () => {
    expect(() => shiftDecimal("1e3", 2)).toThrow();
    expect(() => shiftDecimal("abc", 2)).toThrow();
    expect(() => shiftDecimal("", 2)).toThrow();
  });
});

describe("formatTnd", () => {
  it("keeps the millimes exactly as the calculator sent them", () => {
    expect(plain(formatTnd("1057.332", "fr"))).toBe("1 057,332 TND");
    expect(formatTnd("1057.332", "en")).toBe("1,057.332 TND");
  });

  it("formats big amounts without losing precision", () => {
    expect(formatTnd("9999999.999", "en")).toBe("9,999,999.999 TND");
  });

  it("pads to three decimals", () => {
    expect(formatTnd("800", "en")).toBe("800.000 TND");
  });

  it("refuses invalid input instead of showing NaN", () => {
    expect(() => formatTnd("NaN", "en")).toThrow();
  });
});

describe("formatRate", () => {
  it("shows a return fraction as a percent with at most two decimals", () => {
    expect(formatRate("0.057332", "en")).toBe("+5.73%");
    expect(plain(formatRate("0.057332", "fr"))).toBe("+5,73 %");
  });

  it("keeps the sign of losses", () => {
    expect(formatRate("-0.027780", "en")).toBe("-2.78%");
  });

  it("shows zero without a sign", () => {
    expect(formatRate("0.000000", "en")).toBe("0%");
  });
});

describe("formatPercent", () => {
  it("formats an allocation share given in percent", () => {
    expect(formatPercent("67.5", "en")).toBe("67.5%");
    expect(plain(formatPercent("2.5", "fr"))).toBe("2,5 %");
    expect(formatPercent("80", "en")).toBe("80%");
  });
});

describe("toChartNumber", () => {
  it("converts for drawing only", () => {
    expect(toChartNumber("1057.332")).toBeCloseTo(1057.332);
  });

  it("refuses invalid input", () => {
    expect(() => toChartNumber("x")).toThrow();
  });
});
