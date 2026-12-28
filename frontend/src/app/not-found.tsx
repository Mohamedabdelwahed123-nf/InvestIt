import Link from "next/link";

import styles from "@/components/page.module.css";

export default function NotFound() {
  return (
    <main className={`${styles.page} ${styles.alone}`}>
      <h1>Cette page n&apos;existe pas</h1>
      <p className={styles.intro} lang="en">
        This page does not exist.
      </p>
      <Link className={styles.action} href="/">
        Retour à l&apos;accueil
      </Link>
    </main>
  );
}
