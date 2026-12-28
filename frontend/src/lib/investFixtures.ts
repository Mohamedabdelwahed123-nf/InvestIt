/** Invented figures (not real prices) shaped like the server's answers, for tests only. */

import type { IndexCurve, Past, PastOutcome, PastRow } from "./bourse";

const outcome = (
  label: PastOutcome["label"],
  final_value: string,
  gain: string,
  return_rate: string,
): PastOutcome => ({ label, final_value, gain, return_rate });

const row = (key: PastRow["key"]): PastRow => ({
  key,
  start: "2016-10-04",
  end: "2026-12-25",
  window_count: 2305,
  separate_count: 10,
  losing_count: 523,
  worst: outcome("worst", "851.961", "-148.039", "-0.148039"),
  outcomes: [
    outcome("bad", "937.994", "-62.006", "-0.062006"),
    outcome("average", "1115.585", "115.585", "0.115585"),
    outcome("good", "1371.814", "371.814", "0.371814"),
  ],
});

export const PAST_FIXTURE: Past = {
  source: "SAMPLE",
  reason: null,
  paid_in: "1000",
  rows: [row("index"), row("index_common"), row("funds")],
  fees: { rate: "0.01", total: "21.156" },
  fall: { rate: "-0.2746", peak: "2018-08-28", low: "2020-03-17", recovered: "2023-05-17" },
};

export const CURVE_FIXTURE: IndexCurve = {
  source: "BVMT",
  points: [
    { day: "2016-10-04", value: "5400" },
    { day: "2020-03-17", value: "6100" },
    { day: "2026-12-25", value: "14000" },
  ],
};
