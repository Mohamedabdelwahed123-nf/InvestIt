"use client";

/** State of the exchange page: prices, news, the pretend portfolio and the price alerts. */

import { useCallback, useEffect, useMemo, useState } from "react";

import type { Alert, AlertResult, CompanyNews, Exchange, Order, Portfolio } from "@/lib/bourse";
import { BourseClient } from "@/lib/bourseClient";
import type { RequestErrorCode } from "@/lib/request";
import { savedAlerts, savedOrders, saveAlerts, saveOrders } from "@/lib/wallet";

export interface ReadyBourse {
  readonly status: "ready";
  readonly exchange: Exchange;
  readonly news: readonly CompanyNews[];
  readonly orders: readonly Order[];
  /** Null when the server could not compute the saved orders. */
  readonly portfolio: Portfolio | null;
  readonly alerts: readonly Alert[];
  /** One result per alert, in the same order. */
  readonly results: readonly AlertResult[];
}

export type BourseState =
  | { readonly status: "loading" }
  | { readonly status: "error"; readonly code: RequestErrorCode }
  | ReadyBourse;

export interface UseBourse {
  readonly client: BourseClient;
  readonly state: BourseState;
  readonly retry: () => void;
  /** Keep a list of orders the server has accepted, with its result. */
  readonly keepOrders: (orders: readonly Order[], portfolio: Portfolio) => void;
  readonly reset: () => Promise<void>;
  /** Resolves to false when the alerts could not be checked; nothing changes then. */
  readonly setAlerts: (alerts: readonly Alert[]) => Promise<boolean>;
}

async function load(client: BourseClient): Promise<BourseState> {
  const [orders, alerts] = [savedOrders(), savedAlerts()];
  const [exchange, news, portfolio, results] = await Promise.all([
    client.exchange(),
    client.news(),
    client.portfolio(orders),
    client.alerts(alerts),
  ]);
  if (!exchange.ok) return { status: "error", code: exchange.code };
  return {
    status: "ready",
    exchange: exchange.data,
    news: news.ok ? news.data : [],
    orders,
    portfolio: portfolio.ok ? portfolio.data : null,
    alerts,
    results: results.ok ? results.data : [],
  };
}

export function useBourse(baseUrl: string, fetchImpl?: typeof fetch): UseBourse {
  const client = useMemo(() => new BourseClient(baseUrl, fetchImpl), [baseUrl, fetchImpl]);
  const [state, setState] = useState<BourseState>({ status: "loading" });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let isCurrent = true;
    void load(client).then((loaded) => {
      if (isCurrent) setState(loaded);
    });
    return () => {
      isCurrent = false;
    };
  }, [client, attempt]);

  const change = useCallback((part: Partial<ReadyBourse>) => {
    setState((current) => (current.status === "ready" ? { ...current, ...part } : current));
  }, []);

  const retry = useCallback(() => {
    setState({ status: "loading" });
    setAttempt((n) => n + 1);
  }, []);

  const keepOrders = useCallback(
    (orders: readonly Order[], portfolio: Portfolio) => {
      saveOrders(orders);
      change({ orders, portfolio });
    },
    [change],
  );

  const reset = useCallback(async () => {
    const empty = await client.portfolio([]);
    if (empty.ok) keepOrders([], empty.data);
  }, [client, keepOrders]);

  const setAlerts = useCallback(
    async (alerts: readonly Alert[]) => {
      const results = await client.alerts(alerts);
      if (!results.ok) return false;
      saveAlerts(alerts);
      change({ alerts, results: results.data });
      return true;
    },
    [client, change],
  );

  return { client, state, retry, keepOrders, reset, setAlerts };
}
