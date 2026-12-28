"use client";

import { useEffect, useState } from "react";

import type { IndexCurve } from "@/lib/bourse";
import type { BourseClient } from "@/lib/bourseClient";

/** The index over its whole history. Null until it is read, or for good when it cannot be. */
export function useIndexCurve(client: BourseClient | null): IndexCurve | null {
  const [curve, setCurve] = useState<IndexCurve | null>(null);
  useEffect(() => {
    if (!client) return;
    let isCurrent = true;
    void client.indexCurve().then((loaded) => {
      if (isCurrent && loaded.ok && loaded.data.points.length > 1) setCurve(loaded.data);
    });
    return () => {
      isCurrent = false;
    };
  }, [client]);
  return curve;
}
