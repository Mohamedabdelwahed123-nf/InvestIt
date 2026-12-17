/**
 * Arithmetic for scroll-driven motion. Every beat is a range of scroll progress (0..1), eased
 * inside its range. Pure functions: nothing here touches the DOM.
 */

export function clamp(value: number, min = 0, max = 1): number {
  return Math.min(max, Math.max(min, value));
}

/** Where `value` sits between `from` and `to`, clamped to 0..1. */
export function range(value: number, from: number, to: number): number {
  return clamp((value - from) / (to - from));
}

export function easeOutCubic(t: number): number {
  return 1 - (1 - t) ** 3;
}

/**
 * Progress through a tall section whose child is `position: sticky`: 0 when the section's top
 * meets the viewport top, 1 when the pinned child is about to unpin.
 */
export function pinProgress(top: number, height: number, viewport: number): number {
  return clamp(-top / Math.max(1, height - viewport));
}
