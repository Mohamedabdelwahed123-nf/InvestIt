# Invesit — Technical Plan

## Goal
An educational assistant for Tunisian savers. It explains and compares two investment plans
(Cautious vs Growth) for a given amount and horizon. It never recommends, never promises returns,
and never handles money — the user invests on their own at a licensed CMF provider.

## Core principle
**The AI talks, the calculator counts.** Every number shown to the user comes from plain Python
with `Decimal`. Language models only explain and argue using tool outputs.

## What users can invest in (the app's menu, safest to riskiest)
1. Bond SICAV (obligataire) — stable, withdraw anytime, emergency money / under 1 year
2. National bond loan (emprunt obligataire national) — fixed interest, locked for years, only when a tranche is open
3. Mixed SICAV (mixte) — half bonds, half shares, 1–5 years
4. Equity SICAV / FCP (actions) — mostly Tunisian shares, 5+ years
5. Individual stocks (Bourse de Tunis) — explained only, never allocated in plans

Not covered: ETFs (none in Tunisia), crypto, foreign markets.

Also covered since Day 13 (owner's request): everyday prices, shortages and news (`/prix`), without AI.

## Architecture
```
Client (CLI / Swagger now, Next.js last)
        │  POST /chat (SSE)
        ▼
FastAPI  ──►  LangGraph
               intake (moderator, strong model) ──interrupt──► asks missing questions
               calculate ──MCP──► calculator server (no AI)
               cautious_agent ┐ parallel (cheap model)
               growth_agent   ┘
               moderator_summary (trade-off, no verdict)
               safety_check (rules → LLM judge) ── fail → rewrite (max 2)
                                                   │
Calculator MCP server: make_plan · simulate · fund_stats · get_nav_history
        ▼
Postgres 16: funds, nav_prices, data_flags, LangGraph checkpoints
pgvector:   prospectus chunks (RAG with citations)
Langfuse:   traces, cost, evals
```

## Stack
Python 3.12 · uv · ruff · pytest + hypothesis · FastAPI · LangGraph · MCP Python SDK (FastMCP)
· langchain-mcp-adapters · SQLAlchemy 2.0 + Alembic · Postgres 16 + pgvector · Langfuse
· Docker Compose · GitHub Actions. Frontend: Next.js (last).
LLM provider: not chosen yet — configured through `LLM_PROVIDER` / `LLM_MODEL`.

## Repository layout
```
backend/
  calculator/core/   money.py, stats.py, plans.py, simulate.py   (pure, no DB, no AI)
  calculator/        repository adapter, mcp_server.py
  agents/            llm.py, state.py, graph.py, nodes/, prompts/, cli.py
  safety/            rules.py, llm_judge.py
  api/               main.py, chat.py, schemas.py, errors.py, ratelimit.py, bodylimit.py
  rag/               chunking, embeddings, store (pgvector), ingest, retrieve
  evals/             scenarios, metrics, runner, report, Langfuse upload (CLI)
  data/              sample/, load_csv.py, cmf_parser.py, raw/, prospectuses/
  db/                models.py, repository.py, migrations/
  tests/             unit/, integration/, evals/ (scenarios/*.yaml)
frontend/            Next.js (last)
docs/                PLAN.md, DAILY_TASKS.md, PROGRESS.md, EVALS.md
docker-compose.yml
```

## Data model
- `funds(id, code UNIQUE, name, manager, category, currency DEFAULT 'TND')`
  category ∈ bond_sicav | national_bond | mixed_sicav | equity_sicav | equity_fcp
- `nav_prices(fund_id, date, nav NUMERIC(18,6), source)` UNIQUE(fund_id, date)
- `data_flags(fund_id, date, issue, created_at)`

## Calculator rules (first version — exact rules in "Calculator plans" below)
- No emergency fund → that part goes to bond SICAV first.
- Horizon < 12 months → no equity.
- National bond loan only when the horizon is long enough to lock the money.
- Growth profile shifts towards mixed/equity within the user's risk tolerance.
- Individual stocks are never allocated.
- Allocations always sum exactly to the amount; no negative parts.
- Simulation: p10 / p50 / p90 over historical rolling windows of the horizon (deterministic).

## Calculator statistics (Day 3, `calculator/core/stats.py`)
- Money: `Decimal` only (floats refused), TND rounded half-up to 3 decimals; rates are fractions
  rounded half-up to 6 decimals. `allocate()` splits by weights with largest remainder so the
  parts always sum exactly to the amount.
- A NAV series holds trading days only; weekends/holidays are absent and returns are taken
  between consecutive observations. Duplicate dates or NAV <= 0 are errors.
- Time is calendar time, 1 year = 365.25 days.
- Annualised return = (last/first)^(365.25/days) - 1.
- Annualised volatility = sample std of observation returns x sqrt(returns / (days/365.25)).
- Max drawdown = worst fall from the running peak (<= 0).
- Worst 12-month return = min over observations >= 12 months after start of NAV / (last NAV on
  or before the same day 12 months earlier) - 1; `None` if the series is shorter than 12 months.
- Gap = more than 7 calendar days between observations (reported, not an error).
- `fund_stats` needs >= 20 observations (`InsufficientDataError` otherwise).
- Category stats = equal-weight mean of annualised return and volatility, worst max drawdown and
  worst 12-month return across the category's funds.

## Calculator plans (Day 4, `calculator/core/plans.py`)
`make_plan(amount, months, risk_tolerance, has_emergency_fund, profile, *, national_bond_open=False)`
- Inputs: amount > 0 TND (≤ 3 decimals), months 1–600 (whole number), risk_tolerance
  `low` (a 10% drop would worry me a lot) | `medium` (a bit) | `high` (not much),
  profile `cautious` | `growth`, booleans for the emergency fund and an open national bond tranche.
- No emergency fund → 30% of the amount goes to bond SICAV first, as a separate `emergency` line.
  The profile weights apply to the remaining investable part.
- Base weights (bond SICAV / mixed SICAV / equity SICAV, % of the investable part):

  | Horizon | Cautious | Growth |
  |---|---|---|
  | < 12 months | 100 / 0 / 0 | 100 / 0 / 0 |
  | 12–35 months | 80 / 20 / 0 | 50 / 40 / 10 |
  | 36–59 months | 60 / 30 / 10 | 30 / 40 / 30 |
  | ≥ 60 months | 50 / 30 / 20 | 20 / 30 / 50 |
- Equity exposure = equity + ½ mixed. Cap by risk tolerance: low 15, medium 35, high 65 (% of the
  investable part); the cautious profile gets half of that cap. Over the cap, equity moves to bond
  SICAV first, then mixed (2 points of mixed per point of exposure).
- National bond loan only if months ≥ 60 **and** a tranche is open: it takes half of the
  investment bond share. The emergency reserve is never locked in it.
- Plans use bond_sicav, national_bond, mixed_sicav, equity_sicav only (equity FCPs and individual
  stocks are never allocated). Amounts are split with `allocate` (exact millimes).
- Guarantees (hypothesis-tested): parts sum exactly to the amount, no negative part, percents sum
  to 100, cautious exposure ≤ growth exposure, and for horizons ≥ 12 months the two plans differ.
- Each plan carries plain-text `notes` explaining which rules fired (for the agents to quote).

## Calculator simulation (Day 4, `calculator/core/simulate.py`)
`simulate(plan, months, history, *, min_windows=20)`
- `history` maps each category of the plan to one NAV series (`equal_weight_index` builds a
  buy-and-hold, base-100 equal-weight index of a category's funds on their common dates).
- A window ends on every observation date d (of any used series) with d ≤ the earliest series end
  and d − `months` calendar months (month-end clamped) ≥ the latest series start. Each category is
  valued at its last NAV on or before a day, so all lines share the same window.
- Window value = Σ line amount × NAV(d) / NAV(base). No rebalancing, fees or taxes.
- bad / average / good = p10 / p50 / p90 of the window values (linear interpolation), rounded to
  millimes; `return_rate` is a fraction with 6 decimals. No randomness.
- Fewer than `min_windows` windows (or none) → `InsufficientHistoryError` with a clear message.

## Calculator MCP server (Day 5, `calculator/mcp_server.py`)
- SDK: official MCP Python SDK, pinned `mcp>=1.30,<2` (`FastMCP`). mcp 2.x renamed FastMCP to
  `MCPServer`, and `langchain-mcp-adapters` (Day 6) still requires `mcp<2`.
- Layers: `schemas.py` (pydantic in/out) → `service.py` (`CalculatorService`, repository injected)
  → `mcp_server.py` (`build_server(repository)`). The API (Day 8) reuses schemas and service.
- Tools (all read-only, deterministic):
  - `make_plan(amount, months, risk_tolerance, has_emergency_fund, national_bond_open=false,
    profile=null)` → both plans (or one profile) + disclaimer.
  - `simulate(same inputs)` → per profile: the plan, window count/range, bad/average/good
    outcomes; `method`, `data_sources` (e.g. `["SAMPLE"]`), disclaimer. Category history = equal-
    weight index of the category's funds.
  - `fund_stats(fund_id | category)` → one fund's stats, or category stats plus every fund (ids).
  - `get_nav_history(fund_id, start?, end?)` → fund + NAV points.
- Validation: amount > 0, ≤ 10,000,000 TND, ≤ 3 decimals, finite; months 1–360 (strict int);
  enums; strict booleans; unknown fields refused; start ≤ end; exactly one of fund_id/category.
- Output: Decimals are JSON strings, dates ISO. Errors: invalid input and known calculator errors
  are short tool errors; anything unexpected is logged and returned as "internal error in <tool>".
- Run: `python -m backend.calculator.mcp_server [--sample] [--db-url URL]
  [--transport stdio|streamable-http]`.

## Agents part 1 (Day 6, `agents/`)
- `llm.py`: `make_llm(role)` — `strong` (moderator) uses `LLM_MODEL`, `cheap` (debaters) uses
  `LLM_MODEL_CHEAP` (falls back to `LLM_MODEL`). Providers anthropic / openai / mistral / google /
  ollama are imported lazily (`langchain-<provider>` installed only once chosen), temperature 0.
  `fake` → `OfflineChatModel` (keyword reader, no key). Tests use `testing.ScriptedChatModel`.
- `state.py`: `InvesitState` TypedDict (messages with `add_messages`, language, intake fields,
  missing/invalid, questions_asked, plan_cautious, plan_growth, sims, calc_error, data_sources,
  disclaimer, arguments, draft, final_answer, rewrites). Money stays `Decimal`.
- Graph: `START → intake → (ask → intake)* → calculate → END` (`give_up` after 8 questions).
  - `intake`: strong model with structured output `IntakeExtraction`; the LLM only transcribes
    (amount as text, horizon as value + unit); code converts years → months (half-up) and
    validates with the calculator's own pydantic types. Invalid values are cleared and re-asked.
  - `ask`: ONE fixed question (prompts/questions.toml, fr/en) via `interrupt()`; the answer is
    appended as messages (`AIMessage(name="ask_<field>")` + `HumanMessage`).
  - `calculate`: calls `make_plan` then `simulate` through `langchain-mcp-adapters`; stores the
    tool JSON verbatim. Too-short history → plans kept, `sims=None`, `calc_error` set.
  - `national_bond_open` is not asked (market fact, not a user answer): false for now.
- Prompts live in `agents/prompts/` (`intake_system.md`, `questions.toml`).
- CLI: `python -m backend.agents.cli [--sample] [--db-url]` (`make chat`).

## Agents part 2 (Day 7, `agents/` + `safety/`)
- Graph after `calculate`: fan-out to `cautious_agent` and `growth_agent` (cheap model, run in
  parallel; `arguments` has a merge reducer), fan-in to `moderator_summary` (strong model) →
  `safety_check` → `finalize` | back to `moderator_summary` (max `MAX_REWRITES = 2`) |
  `safe_answer`. If `make_plan` fails, the graph ends after `calculate` (no debate).
- `facts.py`: `tool_facts(state)` = verbatim tool outputs (plans, simulations without the repeated
  plan, simulation_error, data_sources). Debaters and moderator see ONLY this JSON (+ the answer
  language), never the conversation; the safety check uses the same facts.
- `safety/rules.py` (no AI): every number in the draft must appear in the facts (formats
  normalised: `1,057.332`, `1 057,332`, `1.057,332`; rounding to the shown decimals allowed when
  ≥ 2 significant digits; return rates may be quoted as %; whole-year horizons); promise words
  EN/FR (guaranteed, risk-free, sure profit, garanti, sans risque, rendement assuré...) unless
  negated ("not guaranteed", "rien n'est garanti"); verdict phrases (I recommend, you should
  choose, je vous recommande...); `with_disclaimer` always appends the calculator disclaimer.
  Feedback lines are fed back to the moderator on a rewrite. Numbers written in words are not
  checked (prompts ask for digits; the Day 10 LLM judge covers the rest).
- `safe_answer`: neutral fr/en template (`prompts/answers.toml`) filled by code from the tool
  outputs only.
- `tracing.py`: `langfuse_callbacks()` → one Langfuse `CallbackHandler` attached to the compiled
  graph with `with_config(callbacks=...)`, so every node and LLM call is traced; `[]` when the
  keys are absent; SDK v3 (`langfuse.langchain`) or v2 (`langfuse.callback`), package optional.
- Prompts: `debater_cautious.md`, `debater_growth.md`, `moderator_system.md`,
  `moderator_rewrite.md`, `answers.toml`. Test fakes: `ScriptedChatModel` (ordered) and
  `KeyedChatModel` (reply chosen by system prompt, for the parallel debaters).

## HTTP API (Day 8, `api/`)
- `main.py`: `create_app(settings, resources)`; `app` for uvicorn. Resources (graph, calculator
  service, checkpointer) are built once in the lifespan (`resources.py`); tests inject their own.
- `POST /chat` (`chat.py`): `thread_id = session_id`. Pending interrupt → `Command(resume=msg)`;
  finished conversation → new turn (per-turn fields reset, history kept); else a new conversation.
  `graph.astream(stream_mode="updates")` → SSE `progress` {node, step} per node, then `question`
  {field, question, language} or `answer` {answer, plans, simulations, simulation_error,
  data_sources, disclaimer} (verbatim calculator outputs) or `error`. Decimal → string in JSON.
  One turn at a time per session (409 otherwise).
- Checkpointer: `AsyncPostgresSaver` on a psycopg pool (`CHECKPOINTER=postgres`, DATABASE_URL);
  its tables (`checkpoint*`) are created by `setup()` and ignored by Alembic autogenerate.
  `CHECKPOINTER=memory` for demos.
- `GET /funds`, `GET /funds/{id}/stats` call `CalculatorService` directly (sync routes, thread
  pool); `GET /health`.
- Envelope `{success, data, error{code, message, details}}` everywhere (`schemas.py`, `errors.py`);
  validation errors list fields, never echo input; 500s are a fixed message (logged server side).
- `ratelimit.py`: in-process sliding window per client IP (`RATE_LIMIT_PER_MINUTE`, `/health` and
  docs exempt). CORS from `CORS_ORIGINS` (GET/POST, Content-Type only).

## Real data and RAG (Day 9, `data/` + `rag/`)
- `data/cmf_parser.py`: CMF bulletin PDF (pypdf, layout text) → NAV rows. Expected format and the
  files the owner must provide: `docs/CMF_FORMAT.md` (built without a real bulletin: TODO adjust).
  French numbers → `Decimal`; last number on a row = the day's NAV; printed names → fund codes via
  `raw/fund_aliases.csv`; unknown names reported, never guessed; source `cmf:<file>`.
- `data/crosscheck.py`: overlapping (fund, day) NAVs of two sources; relative gap
  `|a-b|/a > 1%` (Decimal, 6 dp) → `data_flags` (idempotent: same fund, day and issue stored once).
- `prospectus_chunks(document, page, chunk_index, text, embedding_model, embedding vector)`
  (migration 0002). The vector has no fixed dimension until the embedding provider is chosen, so
  search is an exact cosine scan (`<=>`) filtered by `embedding_model`; add `vector(dim)` + HNSW
  then.
- `rag/chunking.py`: chunks of ≤ 800 chars, 150 overlap, cut on sentence ends or words, never
  across pages (exact page citations). `rag/embeddings.py`: `make_embeddings()` from
  `EMBEDDING_PROVIDER` / `EMBEDDING_MODEL` (fake = offline hashing). `rag/ingest.py`: PDF →
  chunks → embeddings → replace the document (re-runs are safe). `rag/retrieve.py`: `Retriever`
  and the `retrieve` tool: text = passages prefixed by `[document, p. N]`, artifact = passages.
- Moderator: with `RAG_STORE=db` it gets `retrieve` (bind_tools, ≤ 2 rounds, models without tool
  calling just draft). Retrieved passages are kept in `sources` and returned in the `/chat`
  answer (`sources: [{document, page}]`).
- Safety: a citation must match a retrieved (document, page); a sentence carrying a citation may
  quote the numbers of the cited passage; citation page numbers are not checked as numbers;
  promise words are still refused inside cited text.

## Safety judge, evals and hardening (Day 10, `safety/` + `evals/`)
- `safety/llm_judge.py`: second layer, run only on drafts the rules accepted. It uses structured
  output `JudgeVerdict{issues: [{kind: advice|verdict|promise|unsupported_claim, quote, reason}]}`
  and the prompt in `safety/judge_system.md`. It sees the draft, the tool facts and the retrieved
  passages. Each issue becomes a rewrite line, like a rule violation.
  - On/off: `SAFETY_JUDGE` (default off). Model: `LLM_MODEL_JUDGE`, which falls back to
    `LLM_MODEL`. `make_judge_llm()` returns None with the fake provider.
  - Fail closed: if the judge call fails, `judge_failed` is set and `safe_answer` is used. The API
    resets the flag on every new turn.
- Rules, new rule 5: a percentage next to a gain / return word must be a tool **return** (or a
  cited passage number). This stops an allocation share (e.g. 20%) being quoted as a yearly gain.
  Verdict forms "I'd recommend" and "my advice is" were added.
- Evals: `backend/evals/` (scenario schema, eval fake model, metrics, runner, report, Langfuse
  dataset upload, CLI `python -m backend.evals`). The 31 scenarios are in
  `backend/tests/evals/scenarios/`, and `backend/tests/evals/test_evals.py` runs them in pytest.
  Results are in `docs/EVALS.md`.
- Hardening from the backend review:
  - The calculator subprocess gets `DATABASE_URL` through its environment, no longer through argv
    (`ps` showed the password).
  - Request bodies over 16 KB are refused with a 413 envelope (pure ASGI middleware, SSE not
    buffered).
  - A session lock older than 300 s is stale and ignored, so a client that disconnects early no
    longer blocks its conversation.
  - A failing `retrieve` call no longer kills the answer: the moderator gets an error ToolMessage
    and answers without sources.
  - The CMF loader drops repeated (fund, day) rows, refuses conflicting NAVs and reports PDF or
    database errors in one line.

## Frontend (`frontend/`, Next.js 16, App Router)
- One page, French by default (English toggle, remembered in localStorage). Light "savings
  ledger" design: Fraunces + IBM Plex Sans, design tokens in `src/app/globals.css`.
- `lib/api.ts`: `POST /chat` with `fetch` (EventSource cannot POST), SSE parsed with
  `eventsource-parser`; every payload is shape-checked; HTTP 409/413/422/429/500, network
  failures, aborts and broken streams become stable error codes shown as readable messages.
- `hooks/useChat.ts`: pure reducer; session id `web-<uuid>` created on the first send (never
  during render), kept in memory only.
- Results: two plan cards (split bar + amounts; emergency reserve textured), a range-dot chart of
  the bad / average / good final values with the starting amount, a table repeating every value,
  the SAMPLE badge, cited sources and the disclaimer last. Numbers are formatted from the
  calculator's decimal strings (`lib/format.ts`); floats only position chart marks.
- Tests: Vitest + Testing Library (coverage ≥ 80% enforced), Playwright E2E against the backend
  in demo mode (desktop + mobile). CI jobs `frontend` and `e2e`.

- Demo recording: `make web-demo` (Playwright video, `frontend/demo/`, not part of the E2E suite).
- Local ports: website 3000, API 8000, self-hosted Langfuse 3001, Postgres 5432.

## Next
Everything that does not need an owner decision is built. Waiting on the owner (see
`docs/PROGRESS.md`, Day 11): LLM provider, then live evals and a re-recorded demo with it; judge
on/off; server-issued session ids and hosting before going public.

## Phases
| Day | Phase | Done when |
|---|---|---|
| 1 | Foundation: layout, uv, ruff, pytest, Docker Compose, config, CI | pytest + ruff green |
| 2 | Database + data loader + repository | sample data loads, tests green |
| 3 | Calculator core 1: money + stats (TDD) | coverage ≥ 90% |
| 4 | Calculator core 2: plans + simulate (TDD, property tests) | invariants pass |
| 5 | MCP server with 4 tools | all tools callable end to end |
| 6 | Agents 1: LLM factory, state, intake, calculate, CLI | graph reaches calculation in tests |
| 7 | Agents 2: debate, moderator, safety rules, Langfuse | 1,000 TND scenario end to end |
| 8 | FastAPI: /chat SSE, funds, stats, health, checkpointer | full flow via API |
| 9 | Real data: CMF parser, 2nd-source check, RAG with citations | ingestion + retrieval tested |
| 10 | LLM judge, 30-scenario evals, hardening, docs | evals report, CI green |
| 11 | Frontend (Next.js chat + charts), Windows line endings, demo recording | unit + E2E green, CI jobs |
| 12+ | Owner decisions, live evals, final demo video | — |

## Risks
- HIGH — CMF data is in PDFs: start with labelled sample data, real parser on Day 9.
- HIGH — LLM invents numbers: numbers-must-match-tool-outputs rule from Day 7, return-rate rule
  and 31-scenario evals on Day 10 (`docs/EVALS.md`).
- HIGH — looks like investment advice: no verdict, disclaimer always, never touches money.
- LOW — LLM cost: cheap models for debaters, tracked in Langfuse.
