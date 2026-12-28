/** The pretend orders and price alerts of this browser. Kept in localStorage only. */

import type { Alert, Order } from "./bourse";
import { isAlert, isOrder } from "./bourseClient";

export const ORDERS_KEY = "invesit.orders";
export const ALERTS_KEY = "invesit.alerts";
/** Same limits as the server. */
export const MAX_ORDERS = 150;
export const MAX_ALERTS = 30;

function read<T>(key: string, check: (v: unknown) => v is T): readonly T[] {
  try {
    const saved: unknown = JSON.parse(window.localStorage.getItem(key) ?? "[]");
    return Array.isArray(saved) ? saved.filter(check) : [];
  } catch {
    return [];
  }
}

function write(key: string, value: readonly unknown[]): void {
  try {
    window.localStorage.setItem(key, JSON.stringify(value));
  } catch {
    // storage disabled or full: it lasts until the page is closed
  }
}

export const savedOrders = (): readonly Order[] => read(ORDERS_KEY, isOrder);
export const saveOrders = (orders: readonly Order[]): void => write(ORDERS_KEY, orders);
export const savedAlerts = (): readonly Alert[] => read(ALERTS_KEY, isAlert);
export const saveAlerts = (alerts: readonly Alert[]): void => write(ALERTS_KEY, alerts);
