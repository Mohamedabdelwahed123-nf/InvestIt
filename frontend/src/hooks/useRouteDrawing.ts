"use client";

import { type RefObject, useEffect } from "react";

import { LEG_COUNT } from "@/lib/route";
import { clamp, easeOutCubic, pinProgress, range } from "@/lib/scroll";

/** Scroll kept at each end of the stage, to arrive before the first leg and leave after the last. */
const WINDOW: readonly [number, number] = [0.05, 0.92];

interface Elements {
  readonly legs: readonly SVGPathElement[];
  readonly lengths: readonly number[];
  readonly riders: readonly SVGGElement[];
  readonly nodes: readonly SVGGElement[];
  readonly steps: readonly HTMLElement[];
  readonly readout: HTMLElement | null;
}

function collect(section: HTMLElement): Elements {
  const legs = [...section.querySelectorAll<SVGPathElement>("path[data-leg]")];
  return {
    legs,
    lengths: legs.map((p) => p.getTotalLength()),
    riders: [...section.querySelectorAll<SVGGElement>("[data-rider]")],
    nodes: [...section.querySelectorAll<SVGGElement>("[data-node-leg]")],
    steps: [...section.querySelectorAll<HTMLElement>("[data-step]")],
    readout: section.querySelector<HTMLElement>("[data-readout]"),
  };
}

/** Draws every leg to the scroll position `u` (0..LEG_COUNT). Returns the active leg. */
export function paintRoute(u: number, els: Elements): number {
  const current = clamp(Math.floor(u), 0, LEG_COUNT - 1);
  const progress = (path: SVGPathElement) => easeOutCubic(clamp(u - Number(path.dataset.leg)));

  els.legs.forEach((path) => {
    path.style.strokeDashoffset = String(1 - progress(path));
  });
  els.riders.forEach((rider) => {
    const i = Number(rider.dataset.rider);
    const path = els.legs[i];
    const k = progress(path);
    const show = Number(path.dataset.leg) === current && k > 0 && k < 1;
    rider.style.opacity = show ? "1" : "0";
    if (!show) return;
    const pt = path.getPointAtLength(els.lengths[i] * k);
    rider.setAttribute("transform", `translate(${pt.x} ${pt.y})`);
  });
  els.nodes.forEach((node) => {
    node.toggleAttribute("data-on", u >= Number(node.dataset.nodeLeg) + 1);
  });
  return current;
}

function showStep(current: number, els: Elements): void {
  els.steps.forEach((li, i) => li.toggleAttribute("data-active", i === current));
  if (els.readout) els.readout.textContent = String(current + 1).padStart(2, "0");
}

/**
 * Runs the route's scroll drawing: one requestAnimationFrame loop, only while the section is on
 * screen, writing styles straight onto the SVG (no React state while scrolling). Does nothing
 * under reduced motion or without IntersectionObserver: the diagram then stays fully drawn.
 */
export function useRouteDrawing(ref: RefObject<HTMLElement | null>, key: unknown, isReduced: boolean): void {
  useEffect(() => {
    const section = ref.current;
    if (!section || isReduced || typeof IntersectionObserver === "undefined") return;

    const els = collect(section);
    section.dataset.live = "";
    let raf = 0;
    let last = -1;
    let active = -1;

    const frame = () => {
      raf = requestAnimationFrame(frame);
      const rect = section.getBoundingClientRect();
      const p = pinProgress(rect.top, rect.height, window.innerHeight);
      if (Math.abs(p - last) < 0.00005) return;
      last = p;
      const current = paintRoute(range(p, ...WINDOW) * LEG_COUNT, els);
      if (current !== active) showStep((active = current), els);
    };

    const observer = new IntersectionObserver(([entry]) => {
      cancelAnimationFrame(raf);
      if (entry?.isIntersecting) raf = requestAnimationFrame(frame);
    });
    observer.observe(section);

    return () => {
      observer.disconnect();
      cancelAnimationFrame(raf);
      delete section.dataset.live;
    };
  }, [ref, key, isReduced]);
}
