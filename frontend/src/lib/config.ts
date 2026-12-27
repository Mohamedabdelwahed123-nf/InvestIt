/** Backend base URL, inlined at build time. Defaults to the local `make api-demo` server. */
export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(
  /\/+$/,
  "",
);
