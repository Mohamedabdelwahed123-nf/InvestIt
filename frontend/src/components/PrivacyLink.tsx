import Link from "next/link";

import { PRIVACY_TEXT } from "@/lib/privacyText";
import type { Language } from "@/lib/types";

import styles from "./page.module.css";

/** At the bottom of every page. */
export function PrivacyLink({ language }: { readonly language: Language }) {
  return (
    <Link className={styles.privacyLink} href="/confidentialite">
      {PRIVACY_TEXT[language].link}
    </Link>
  );
}
