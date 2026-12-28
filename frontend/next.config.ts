import type { NextConfig } from "next";

const isDev = process.env.NODE_ENV === "development";
const apiUrl = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
/** The API is on the same address in production ("/api"), elsewhere on a developer's computer. */
const apiOrigin = apiUrl.startsWith("/") ? "" : ` ${new URL(apiUrl).origin}`;

/**
 * No outside script, frame, font or image. Inline scripts stay allowed: the pages are prepared at
 * build time, and a one-time code per visit (nonce) would need every page rebuilt for each visitor.
 * The site shows no HTML written by users.
 */
const contentSecurityPolicy = [
  "default-src 'self'",
  `script-src 'self' 'unsafe-inline'${isDev ? " 'unsafe-eval'" : ""}`,
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data:",
  "font-src 'self'",
  `connect-src 'self'${apiOrigin}${isDev ? " ws:" : ""}`,
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "frame-ancestors 'none'",
].join("; ");

const nextConfig: NextConfig = {
  // Pin the workspace root: a stray lockfile in the user's home folder must not be picked up.
  turbopack: { root: __dirname },
  cacheComponents: true,
  partialPrefetching: true,
  poweredByHeader: false,
  // A small self-contained server for the container image (frontend/Dockerfile).
  output: process.env.NEXT_OUTPUT === "standalone" ? "standalone" : undefined,
  headers: async () => [
    {
      source: "/:path*",
      headers: [
        { key: "Content-Security-Policy", value: contentSecurityPolicy },
        { key: "X-Content-Type-Options", value: "nosniff" },
        { key: "X-Frame-Options", value: "DENY" },
        { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
        { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
      ],
    },
  ],
};

export default nextConfig;
