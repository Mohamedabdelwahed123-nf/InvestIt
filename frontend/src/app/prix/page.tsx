import type { Metadata } from "next";

import { MarketApp } from "@/components/market/MarketApp";
import { API_URL } from "@/lib/config";

export const metadata: Metadata = {
  title: "Prix du quotidien en Tunisie — Invesit",
  description:
    "Ce qui monte, ce qui baisse et ce qui manque : prix de gros publiés, actualités et votes, " +
    "produit par produit.",
};

export default function PricesPage() {
  return <MarketApp apiUrl={API_URL} />;
}
