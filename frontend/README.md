# Invesit — frontend

Next.js (App Router, TypeScript) chat for the Invesit API. The page streams one turn at a time
from `POST /chat` (Server-Sent Events), shows the questions, then the two plans, the
bad / average / good outcomes and, always last, the disclaimer.

**Rule: the website never computes a number.** Money, rates and percents arrive as decimal
strings from the calculator; `src/lib/format.ts` only formats them (exact, no floats). Floats are
used for chart positions only.

## Run

```bash
make api-demo          # from the repo root: backend on :8000, no Docker, no API key
cd frontend
npm install
npm run dev            # http://localhost:3000 (French by default, English toggle)
```

`NEXT_PUBLIC_API_URL` sets the backend URL (default `http://localhost:8000`, inlined at build
time). The backend must allow the site's origin in `CORS_ORIGINS` (default
`["http://localhost:3000"]`).

## Check

```bash
npm run lint && npm run typecheck
npm test               # Vitest: lib, hooks, components
npm run coverage       # with the 80% threshold
npm run e2e            # Playwright: starts the demo backend (:8010) and the site (:3100)
```

First E2E run: `npx playwright install chromium`.

## Demo video

```bash
npm run demo           # or `make web-demo` from the repo root
```

Plays one French conversation (5,000 DT over 2 years, SAMPLE data, offline keyword reader, no
LLM) on the same servers as the E2E tests and saves `demo-output/invesit-demo.webm` (1280×800,
git-ignored). Re-record with the chosen LLM before publishing it.

## Layout

```
src/app/            layout (fonts, metadata), page, global design tokens
src/components/     InvesitApp (shell), ChatPanel, Results, PlanCard, OutcomeChart
src/hooks/          useChat (reducer + SSE turn), useLanguage (fr/en, localStorage)
src/lib/            api (POST /chat + SSE parsing + payload checks), format, i18n, types
e2e/                full conversation and prices page against the real backend in demo mode
demo/               demo video recording (playwright.demo.config.ts)
```

## Notes

- The session id is a random UUID (`web-…`) created on the first message and kept in memory: a
  reload starts a new conversation. It is a bearer secret for that conversation until the backend
  issues its own ids (see `docs/PROGRESS.md`, owner decisions).
- Every payload from the network is shape-checked before it reaches the UI; unknown or broken
  events become a readable error, never a crash.
- Chart colours were checked for colour-blind safety and contrast against the page background.
  The plan colours (blue / orange) differ from the fund-type ramp (one green, light = most
  stable). A table repeats every chart value.
