"use client";

import { useState } from "react";

import { searchProducts, type Market, type Vote } from "@/lib/market";
import { MARKET_TEXT } from "@/lib/marketText";
import type { Language } from "@/lib/types";
import type { MyVotes } from "@/lib/voter";

import styles from "./market.module.css";
import { ProductRow } from "./ProductRow";

const ALL = "all";

interface ProductListProps {
  readonly market: Market;
  readonly mine: MyVotes;
  readonly language: Language;
  readonly onVote: (productId: string, vote: Vote) => Promise<boolean>;
}

/** Products under their aisle: one aisle at first, all of them on demand or when searching. */
export function ProductList({ market, mine, language, onVote }: ProductListProps) {
  const t = MARKET_TEXT[language];
  const [search, setSearch] = useState("");
  const [aisle, setAisle] = useState(market.categories[0]?.id ?? ALL);
  const found = searchProducts(market.products, search);
  const aisles = market.categories
    .filter((c) => aisle === ALL || c.id === aisle)
    .map((c) => ({ ...c, products: found.filter((p) => p.category === c.id) }))
    .filter((c) => c.products.length > 0);

  // A search looks in every aisle: the reader does not have to know where a product is filed.
  const onSearch = (text: string) => {
    setSearch(text);
    setAisle(ALL);
  };

  return (
    <section className={styles.products} aria-labelledby="products-title">
      <div className={styles.productsHead}>
        <h2 id="products-title">{t.productsTitle}</h2>
        <p>{t.productsIntro}</p>
        <label className={styles.field}>
          {t.search}
          <input type="search" value={search} onChange={(e) => onSearch(e.target.value)} />
        </label>
        <div className={styles.chips} role="group" aria-label={t.categoryLabel}>
          {[{ id: ALL, label: t.allCategories }]
            .concat(market.categories.map((c) => ({ id: c.id, label: c.name[language] })))
            .map(({ id, label }) => (
              <button key={id} type="button" aria-pressed={id === aisle} onClick={() => setAisle(id)}>
                {label}
              </button>
            ))}
        </div>
      </div>

      <div className={styles.aisles} aria-live="polite">
        {aisles.length === 0 && <p className={styles.empty}>{t.noProduct(search.trim())}</p>}
        {aisles.map((c) => (
          <section key={c.id} aria-labelledby={`aisle-${c.id}`}>
            <h3 id={`aisle-${c.id}`}>{c.name[language]}</h3>
            <ul className={styles.rows}>
              {c.products.map((p) => (
                <ProductRow
                  key={p.id}
                  product={p}
                  mine={mine[p.id]}
                  language={language}
                  onVote={onVote}
                />
              ))}
            </ul>
          </section>
        ))}
      </div>
    </section>
  );
}
