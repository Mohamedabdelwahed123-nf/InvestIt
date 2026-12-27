import type { Direction, Vote } from "@/lib/market";

import styles from "./market.module.css";

const PATHS: Readonly<Record<Direction | Vote, string>> = {
  up: "M8 13V3M3.5 7.5 8 3l4.5 4.5",
  down: "M8 3v10M3.5 8.5 8 13l4.5-4.5",
  same: "M3 6h10M3 10h10",
  stable: "M3 6h10M3 10h10",
  shortage: "M4 4l8 8M12 4l-8 8",
  missing: "M4 4l8 8M12 4l-8 8",
  info: "M3 4h10M3 8h10M3 12h6",
};

/** Small arrow, equals or cross; always next to the word it illustrates. */
export function MoveIcon({ move }: { readonly move: Direction | Vote }) {
  return (
    <svg className={styles.icon} viewBox="0 0 16 16" aria-hidden="true" focusable="false">
      <path
        d={PATHS[move]}
        fill="none"
        stroke="currentColor"
        strokeWidth="1.75"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}
