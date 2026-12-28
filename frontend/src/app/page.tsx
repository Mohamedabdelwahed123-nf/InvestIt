import type { Metadata } from "next";

import { InvesitApp } from "@/components/InvesitApp";
import { API_URL } from "@/lib/config";

export const metadata: Metadata = {
  title: "Investir en Tunisie, pour comprendre — Invesit",
  description:
    "Votre montant dans deux plans de fonds tunisiens et, à part, dans la Bourse de Tunis : ce que " +
    "le passé aurait donné, pertes comprises. Estimation éducative, pas un conseil.",
};

export default function Home() {
  return <InvesitApp apiUrl={API_URL} />;
}
