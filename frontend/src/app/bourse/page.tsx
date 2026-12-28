import type { Metadata } from "next";

import { BourseApp } from "@/components/bourse/BourseApp";
import { API_URL } from "@/lib/config";

export const metadata: Metadata = {
  title: "Bourse de Tunis, pour apprendre — Invesit",
  description:
    "Cours de clôture des actions tunisiennes et portefeuille fictif de 10 000 dinars, comparé à un " +
    "fonds obligataire. Aucun argent réel, aucun conseil.",
};

export default function BoursePage() {
  return <BourseApp apiUrl={API_URL} />;
}
