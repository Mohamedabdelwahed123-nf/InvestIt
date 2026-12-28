"use client";

import styles from "@/components/page.module.css";

/** Shown instead of a blank page when something breaks in the browser. */
export default function PageError({ retry }: { readonly retry: () => void }) {
  return (
    <main className={`${styles.page} ${styles.alone}`}>
      <h1>Une erreur est survenue</h1>
      <p className={styles.intro} lang="en">
        Something went wrong on this page.
      </p>
      <button type="button" className={styles.action} onClick={() => retry()}>
        Réessayer
      </button>
    </main>
  );
}
