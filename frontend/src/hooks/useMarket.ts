"use client";

/** State of the prices page: products, headlines and this browser's votes. */

import { useCallback, useEffect, useMemo, useState } from "react";

import {
  MarketClient,
  type Loaded,
  type Market,
  type MarketErrorCode,
  type NewsItem,
  type Vote,
  type VoteCounts,
} from "@/lib/market";
import { myVotes, rememberVotes, voterId, type MyVotes } from "@/lib/voter";

export type MarketState =
  | { readonly status: "loading" }
  | { readonly status: "error"; readonly code: MarketErrorCode }
  | {
      readonly status: "ready";
      readonly market: Market;
      readonly news: readonly NewsItem[];
      readonly mine: MyVotes;
    };

export interface UseMarket {
  readonly state: MarketState;
  readonly retry: () => void;
  /** Resolves to false when the vote was not saved. */
  readonly vote: (productId: string, vote: Vote) => Promise<boolean>;
  readonly suggest: (name: string, category: string) => Promise<boolean>;
}

const LOADING: MarketState = { status: "loading" };

function toState(market: Loaded<Market>, news: Loaded<readonly NewsItem[]>): MarketState {
  if (!market.ok) return { status: "error", code: market.code };
  if (!news.ok) return { status: "error", code: news.code };
  return { status: "ready", market: market.data, news: news.data, mine: myVotes() };
}

function withVote(state: MarketState, id: string, vote: Vote, counts: VoteCounts): MarketState {
  if (state.status !== "ready") return state;
  const products = state.market.products.map((p) => (p.id === id ? { ...p, votes: counts } : p));
  return {
    ...state,
    market: { ...state.market, products },
    mine: { ...state.mine, [id]: vote },
  };
}

export function useMarket(baseUrl: string, fetchImpl?: typeof fetch): UseMarket {
  const client = useMemo(() => new MarketClient(baseUrl, fetchImpl), [baseUrl, fetchImpl]);
  const [state, setState] = useState<MarketState>(LOADING);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let isCurrent = true;
    void Promise.all([client.market(), client.news()]).then(([market, news]) => {
      if (isCurrent) setState(toState(market, news));
    });
    return () => {
      isCurrent = false;
    };
  }, [client, attempt]);

  const retry = useCallback(() => {
    setState(LOADING);
    setAttempt((n) => n + 1);
  }, []);

  const vote = useCallback(
    async (productId: string, choice: Vote) => {
      const result = await client.vote(productId, voterId(), choice);
      if (!result.ok) return false;
      rememberVotes({ ...myVotes(), [productId]: choice });
      setState((current) => withVote(current, productId, choice, result.data));
      return true;
    },
    [client],
  );

  const suggest = useCallback(
    async (name: string, category: string) =>
      (await client.suggest(name, category, voterId())).ok,
    [client],
  );

  return { state, retry, vote, suggest };
}
