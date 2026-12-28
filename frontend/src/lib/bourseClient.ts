/** Client of `/bourse`. Every payload is checked field by field before the page uses it. */

import type {
  Alert,
  AlertResult,
  CompanyNews,
  Exchange,
  IndexCurve,
  Order,
  Past,
  PastRequest,
  Portfolio,
  StockDetail,
} from "./bourse";
import { request, type Loaded } from "./request";
import { isDecimal, isListOf, isNumber, isObject, isOneOf, isString, isWebUrl } from "./validate";

const NEWS_LIMIT = 12;
const DAY = /^\d{4}-\d{2}-\d{2}$/;

type Check = (v: unknown) => boolean;
type Guard<T> = (v: unknown) => v is T;

/** An object whose listed fields all pass their check. */
const shape =
  (fields: Readonly<Record<string, Check>>): Check =>
  (v) =>
    isObject(v) && Object.entries(fields).every(([name, check]) => check(v[name]));
const orNull =
  (check: Check): Check =>
  (v) =>
    v === null || check(v);
const listOf =
  (check: Check): Check =>
  (v) =>
    isListOf(v, check);
const oneOf =
  (...allowed: readonly string[]): Check =>
  (v) =>
    isOneOf(v, allowed);

const isDay: Check = (v) => isString(v) && DAY.test(v);
const RATES = { change_rate: orNull(isDecimal), year_change_rate: orNull(isDecimal) };
const isPoint = shape({ day: isDay, value: isDecimal });
const isStock = shape({
  ...RATES,
  ticker: isString,
  name: isString,
  close: isDecimal,
  day: isDay,
  jump_day: orNull(isDay),
});
const isArticle = shape({ title: isString, url: isWebUrl, published: isDay, source: isString });
const isComparison = shape({
  start: isDay,
  end: isDay,
  amount: isDecimal,
  value: isDecimal,
  fund_value: isDecimal,
  fund_count: isNumber,
});
const ORDER = {
  ticker: isString,
  side: oneOf("buy", "sell"),
  quantity: Number.isSafeInteger as Check,
  day: isDay,
};

export const isOrder = shape(ORDER) as Guard<Order>;
export const isAlert = shape({
  ticker: isString,
  side: oneOf("above", "below"),
  price: isDecimal,
  since: isDay,
}) as Guard<Alert>;

const isExchange = shape({
  session: orNull(isDay),
  source: isString,
  start_cash: isDecimal,
  fee_rate: isDecimal,
  index: orNull(shape({ ...RATES, value: isDecimal, history: listOf(isPoint) })),
  up: listOf(isString),
  down: listOf(isString),
  stocks: listOf(isStock),
}) as Guard<Exchange>;

const isDetail = shape({
  stock: isStock,
  url: isWebUrl,
  history: listOf(isPoint),
  low: isDecimal,
  high: isDecimal,
  worst_fall_rate: isDecimal,
  comparison: orNull(isComparison),
  news: listOf(isArticle),
}) as Guard<StockDetail>;

const RESULT = { value: isDecimal, gain: isDecimal, gain_rate: isDecimal };
const isPosition = shape({
  ...RESULT,
  ticker: isString,
  quantity: isNumber,
  average_cost: isDecimal,
  price: isDecimal,
});
const isPortfolio = shape({
  ...RESULT,
  cash: isDecimal,
  fees: isDecimal,
  positions: listOf(isPosition),
  trades: listOf(shape({ ...ORDER, price: isDecimal, fee: isDecimal, total: isDecimal })),
  history: listOf(isPoint),
  comparison: orNull(isComparison),
}) as Guard<Portfolio>;

const isNews = listOf(isArticle) as Guard<readonly CompanyNews[]>;
const isAlertResults = listOf(shape({ ticker: isString, reached: orNull(isPoint) })) as Guard<
  readonly AlertResult[]
>;

const isCount: Check = (v) => Number.isSafeInteger(v) && (v as number) >= 0;
const pastOutcome = (...labels: readonly string[]) =>
  shape({
    label: oneOf(...labels),
    final_value: isDecimal,
    gain: isDecimal,
    return_rate: isDecimal,
  });
const isPastRow = shape({
  key: oneOf("index", "index_common", "funds"),
  start: isDay,
  end: isDay,
  window_count: isCount,
  separate_count: isCount,
  losing_count: isCount,
  worst: pastOutcome("worst"),
  outcomes: (v) =>
    isListOf(v, pastOutcome("bad", "average", "good")) && (v as readonly unknown[]).length === 3,
});
const isPast = shape({
  source: isString,
  reason: orNull(oneOf("no_data", "too_short", "mixed_data")),
  paid_in: orNull(isDecimal),
  rows: listOf(isPastRow),
  fees: orNull(shape({ rate: isDecimal, total: isDecimal })),
  fall: orNull(shape({ rate: isDecimal, peak: isDay, low: isDay, recovered: orNull(isDay) })),
}) as Guard<Past>;
const isCurve = shape({ source: isString, points: listOf(isPoint) }) as Guard<IndexCurve>;

export class BourseClient {
  constructor(
    private readonly baseUrl: string,
    private readonly fetchImpl: typeof fetch = (...args) => fetch(...args),
  ) {}

  exchange = (): Promise<Loaded<Exchange>> => this.call("", isExchange);

  news = (): Promise<Loaded<readonly CompanyNews[]>> =>
    this.call(`/news?limit=${NEWS_LIMIT}`, isNews);

  stock = (ticker: string): Promise<Loaded<StockDetail>> =>
    this.call(`/stocks/${encodeURIComponent(ticker)}`, isDetail);

  portfolio = (orders: readonly Order[]): Promise<Loaded<Portfolio>> =>
    this.call("/portfolio", isPortfolio, { orders });

  alerts = (alerts: readonly Alert[]): Promise<Loaded<readonly AlertResult[]>> =>
    this.call("/alerts", isAlertResults, { alerts });

  past = (body: PastRequest): Promise<Loaded<Past>> => this.call("/past", isPast, body);

  indexCurve = (): Promise<Loaded<IndexCurve>> => this.call("/index", isCurve);

  private call<T>(path: string, check: Guard<T>, body?: object): Promise<Loaded<T>> {
    return request(this.fetchImpl, `${this.baseUrl}/bourse${path}`, check, body);
  }
}
