import type { Metadata, Viewport } from "next";
import { Fraunces, IBM_Plex_Sans } from "next/font/google";

import { SITE_URL } from "@/lib/features";

import "./globals.css";

// Display serif for headings and numbers in titles; a sober grotesque for text and data.
const display = Fraunces({
  variable: "--font-fraunces",
  subsets: ["latin"],
  axes: ["opsz"],
  display: "swap",
});

const text = IBM_Plex_Sans({
  variable: "--font-plex",
  subsets: ["latin"],
  weight: ["400", "500", "600"],
  display: "swap",
});

export const metadata: Metadata = {
  metadataBase: new URL(SITE_URL),
  openGraph: { siteName: "Invesit", locale: "fr_TN", type: "website" },
  title: "Invesit — estimation éducative, pas un conseil",
  description:
    "Assistant éducatif pour les épargnants tunisiens : deux plans, Prudent et Croissance, " +
    "calculés sans IA et testés sur l'historique.",
};

export const viewport: Viewport = {
  themeColor: "#fbf8f2",
  viewportFit: "cover",
  // The keyboard shrinks the page instead of covering the message box (Android).
  interactiveWidget: "resizes-content",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="fr" data-scroll-behavior="smooth" className={`${display.variable} ${text.variable}`}>
      <body>{children}</body>
    </html>
  );
}
