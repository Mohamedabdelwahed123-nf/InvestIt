import type { Metadata } from "next";

import { PrivacyPage } from "@/components/PrivacyPage";

export const metadata: Metadata = {
  title: "Confidentialité — Invesit",
  description: "Ce que le site garde, où, et combien de temps. Ni compte, ni publicité, ni cookie.",
};

export default function Page() {
  return <PrivacyPage />;
}
