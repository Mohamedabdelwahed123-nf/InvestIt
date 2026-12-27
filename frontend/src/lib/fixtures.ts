/** Test fixture: the answer the demo API returns for 1000 TND over 12 months (SAMPLE data). */

import type { AnswerPayload, Plan, Simulation } from "./types";

const CAUTIOUS: Plan = {
  profile: "cautious",
  amount_tnd: "1000.000",
  months: 12,
  allocations: [
    { category: "bond_sicav", purpose: "investment", percent: "80", amount_tnd: "800.000" },
    { category: "mixed_sicav", purpose: "investment", percent: "20", amount_tnd: "200.000" },
  ],
  equity_exposure_percent: "10.0",
  notes: ["individual stocks are never allocated"],
};

const GROWTH: Plan = {
  profile: "growth",
  amount_tnd: "1000.000",
  months: 12,
  allocations: [
    { category: "bond_sicav", purpose: "investment", percent: "50", amount_tnd: "500.000" },
    { category: "mixed_sicav", purpose: "investment", percent: "40", amount_tnd: "400.000" },
    { category: "equity_sicav", purpose: "investment", percent: "10", amount_tnd: "100.000" },
  ],
  equity_exposure_percent: "30.0",
  notes: ["individual stocks are never allocated"],
};

function simulation(profile: Simulation["profile"], values: [string, string, string]): Simulation {
  const labels = ["bad", "average", "good"] as const;
  const percentiles = [10, 50, 90];
  return {
    profile,
    months: 12,
    window_count: 522,
    first_window_end: "2024-01-02",
    last_window_end: "2025-12-31",
    outcomes: labels.map((label, i) => {
      const gain = (Number(values[i]) - 1000).toFixed(3);
      return {
        label,
        percentile: percentiles[i],
        final_value_tnd: values[i],
        gain_tnd: gain,
        return_rate: (Number(gain) / 1000).toFixed(6),
      };
    }),
  };
}

export const ANSWER_FIXTURE: AnswerPayload = {
  kind: "plans",
  answer: "Both plans keep most of the money in bond SICAVs.\n\nEstimate based on past data, not advice.",
  language: "en",
  plans: { cautious: CAUTIOUS, growth: GROWTH },
  simulations: {
    cautious: simulation("cautious", ["1057.332", "1066.962", "1080.360"]),
    growth: simulation("growth", ["1027.780", "1046.315", "1077.447"]),
  },
  simulation_error: null,
  data_sources: ["SAMPLE"],
  sources: [{ document: "prospectus-bond-a.pdf", page: 4 }],
  disclaimer:
    "Estimate based on past data, not advice. Past results do not predict future results; " +
    "you can lose money. Invesit never handles your money.",
};
