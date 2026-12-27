"use client";

import { useState } from "react";

import { formatMonth, formatPeriod, formatSignedPercent, formatTnd } from "@/lib/format";
import { VOTES, type Product, type Vote } from "@/lib/market";
import { MARKET_TEXT } from "@/lib/marketText";
import type { Language } from "@/lib/types";

import styles from "./market.module.css";
import { MoveIcon } from "./MoveIcon";
import { Sparkline } from "./Sparkline";

interface ProductRowProps {
  readonly product: Product;
  readonly mine: Vote | undefined;
  readonly language: Language;
  readonly onVote: (productId: string, vote: Vote) => Promise<boolean>;
}

export function ProductRow({ product, mine, language, onVote }: ProductRowProps) {
  const t = MARKET_TEXT[language];
  const { season } = product;
  return (
    <li className={styles.row}>
      <div className={styles.name}>
        <h4>{product.name[language]}</h4>
        {season && (
          <p>
            {t.seasonRow(
              season.direction === "up",
              formatMonth(season.from_month, language),
              formatMonth(season.to_month, language),
            )}
          </p>
        )}
      </div>
      <Price product={product} language={language} />
      <Sparkline points={product.history} language={language} />
      <Votes product={product} mine={mine} language={language} onVote={onVote} />
    </li>
  );
}

function Price({ product, language }: Pick<ProductRowProps, "product" | "language">) {
  const t = MARKET_TEXT[language];
  const { price } = product;
  if (!price) return <p className={styles.noPrice}>{t.noPrice}</p>;
  const change = price.change_percent;
  return (
    <div className={styles.price}>
      <p>
        <strong>{formatTnd(price.price_tnd, language)}</strong> / {product.unit[language]}
      </p>
      <p className={styles.origin}>
        <a href={price.url} target="_blank" rel="noopener noreferrer" title={price.source}>
          {t[price.kind]}, {formatPeriod(price.period, language)}
          <span className={styles.srOnly}>
            {" "}
            {price.source} {t.newTab}
          </span>
        </a>
        {change !== null && (
          <span className={styles.change} data-move={change.startsWith("-") ? "down" : "up"}>
            {formatSignedPercent(change, language)} {t.overOneYear}
          </span>
        )}
      </p>
    </div>
  );
}

function Votes({ product, mine, language, onVote }: ProductRowProps) {
  const t = MARKET_TEXT[language];
  const [isSending, setSending] = useState(false);
  const [hasFailed, setFailed] = useState(false);

  const send = async (vote: Vote) => {
    if (isSending) return;
    setSending(true);
    setFailed(!(await onVote(product.id, vote)));
    setSending(false);
  };

  return (
    <div className={styles.voting}>
      <div
        className={styles.votes}
        role="group"
        aria-label={t.voteLabel(product.name[language])}
        aria-busy={isSending}
      >
        {VOTES.map((vote) => (
          <button
            key={vote}
            type="button"
            data-move={vote}
            aria-pressed={mine === vote}
            onClick={() => void send(vote)}
          >
            <MoveIcon move={vote} />
            {t.votes[vote]} <span>{product.votes[vote]}</span>
          </button>
        ))}
      </div>
      {hasFailed && (
        <p className={styles.fieldError} role="alert">
          {t.voteFailed}
        </p>
      )}
    </div>
  );
}
