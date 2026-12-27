/**
 * Anonymous voter: a random id made by this browser, and the votes it already gave.
 *
 * Kept in localStorage only. If storage is disabled, the id lasts for the page's lifetime.
 */

import { VOTES, type Vote } from "./market";
import { isObject, isOneOf } from "./validate";

export const VOTER_KEY = "invesit.voter";
export const MY_VOTES_KEY = "invesit.votes";

export type MyVotes = Readonly<Record<string, Vote>>;

let memoryId: string | null = null;

function read(key: string): string | null {
  try {
    return window.localStorage.getItem(key);
  } catch {
    return null;
  }
}

function write(key: string, value: string): void {
  try {
    window.localStorage.setItem(key, value);
  } catch {
    // storage disabled or full: the vote still counts, it is only not remembered here
  }
}

export function voterId(): string {
  const saved = read(VOTER_KEY) ?? memoryId;
  if (saved) return saved;
  memoryId = crypto.randomUUID();
  write(VOTER_KEY, memoryId);
  return memoryId;
}

export function myVotes(): MyVotes {
  try {
    const saved: unknown = JSON.parse(read(MY_VOTES_KEY) ?? "{}");
    if (!isObject(saved)) return {};
    const known = Object.entries(saved).filter(([, vote]) => isOneOf(vote, VOTES));
    return Object.fromEntries(known) as MyVotes;
  } catch {
    return {};
  }
}

export function rememberVotes(votes: MyVotes): void {
  write(MY_VOTES_KEY, JSON.stringify(votes));
}
