# Invesit — Progress log

## Day 1 — Foundation (2026-11-24) ✅
**Branch:** `day-1`

### Done
- Repository layout from `docs/PLAN.md`: `backend/{calculator/core, agents, safety, api, data, db,
  tests/{unit,integration,evals}}` as Python packages; `frontend/` placeholder with a README.
- `pyproject.toml` managed by uv (Python 3.12, `uv.lock` committed); ruff (lint + format),
  pytest + pytest-cov (fail under 80%) + hypothesis; `db` and `llm` test markers.
- `Makefile` with `install`, `lint`, `format`, `test`, `up`, `down`.
- `docker-compose.yml`: `pgvector/pgvector:pg16` and self-hosted Langfuse v2 (own Postgres).
  All passwords/secrets come from `.env` (compose fails fast if they are missing).
- `backend/config.py` (pydantic-settings, frozen): `DATABASE_URL`, `LLM_PROVIDER` (default `fake`),
  `LLM_MODEL`, `LLM_MODEL_CHEAP`, `LLM_API_KEY`, Langfuse host/keys (`langfuse_enabled` only when
  both keys are set). Secrets are `SecretStr`. `.env.example` added; `.env` is gitignored.
- GitHub Actions CI (`.github/workflows/ci.yml`): `uv sync --locked`, ruff check, ruff format
  check, pytest on every PR and on pushes to `main`.
- Bilingual `README.md`, this file. `docs/PLAN.md` unchanged.

### Test results
- `uv run ruff check .` → all checks passed; `uv run ruff format --check .` → clean.
- `uv run pytest` → 4 passed, coverage 100% (`backend/config.py`).
- `docker compose --env-file .env.example config` → valid.
- Docker daemon is **not** available in the build environment, so the stack was not started.
  No DB tests exist yet; from Day 2 they will skip cleanly when Postgres is unreachable.

### What is left
- Day 2: SQLAlchemy models, Alembic + pgvector migration, SAMPLE data, loader, repository.

### Decisions for the owner
1. **LLM provider** — still open (`LLM_PROVIDER` accepts fake/anthropic/openai/mistral/google/ollama).
2. **Langfuse version** — compose uses Langfuse v2 (one container + Postgres) for simplicity.
   Langfuse v3 needs ClickHouse, Redis and S3/MinIO; say if you want v3 or Langfuse Cloud instead.
3. **Branch protection** — consider requiring the CI check on `main` before merging.

## Day 2 — Database and data layer (2026-11-25) ✅
**Branch:** `day-2`

### Done
- `backend/db/models.py`: SQLAlchemy 2.0 models for `funds` (code UNIQUE, category CHECK,
  currency default `TND`), `nav_prices` (`NUMERIC(18,6)`, UNIQUE(fund_id, date), CHECK nav > 0)
  and `data_flags` (fund_id, date, issue, created_at). Plain frozen domain types in
  `backend/db/domain.py` (`Category`, `Fund`, `FundRecord`, `NavRecord`, `NavPoint`).
- Alembic (`alembic.ini`, `backend/db/migrations/`): migration `0001` enables `vector` (pgvector)
  and creates the three tables; URL comes from `-x db_url=…` or `DATABASE_URL`, never from the ini.
  `alembic check` reports no drift between models and migration. `make migrate`.
- `backend/data/sample/`: SAMPLE synthetic data — 10 invented funds (2 per category, codes `SMP-`,
  names `SAMPLE …`), daily NAV Mon–Fri 2023-01-02 → 2025-12-31 (7,830 rows, `source = SAMPLE`),
  deterministic generator `generate.py`, README saying it must be replaced by real CMF data.
- `backend/data/load_csv.py`: pydantic-validated loader (positive NAV, Decimal from text only,
  max 6 decimals, ISO dates, known category, known fund code, no duplicate codes/dates, required
  columns). All bad rows reported as `file line N: reason`; nothing is written if any row fails.
  Idempotent upserts (`ON CONFLICT DO UPDATE`). CLI prints friendly errors, no tracebacks.
  `make load-sample`.
- `backend/db/repository.py`: `FundRepository` (list_funds, get_fund, get_nav_history(fund_id,
  start, end), get_category_funds) + `FundWriter` (upsert_funds, upsert_nav_prices) protocols;
  `SqlFundRepository` and `InMemoryFundRepository` (fake). Returns domain types, NAV as Decimal.
- Tests: unit (validation, sample data, models, CLI errors); integration contract tests that run
  the same cases against the fake and against Postgres; Postgres-only tests (migration + pgvector,
  downgrade/upgrade, DB constraints, CLI load).
- CI now runs a `pgvector/pgvector:pg16` service and sets `TEST_DATABASE_URL`, so DB tests run in CI.

### Test results
- `uv run ruff check .` → all checks passed; `uv run ruff format --check .` → clean.
- Without a DB: `uv run pytest` → 39 passed, 10 skipped ("TEST_DATABASE_URL is not set"), coverage 88%.
- With a local Postgres 16 + pgvector 0.6 (`TEST_DATABASE_URL` set) → 49 passed, coverage 97.8%.
  Docker containers could not be used here, so a local Postgres 16 cluster (+ apt pgvector) was
  started instead; `alembic upgrade/downgrade` and `load_csv` were run against it (loading twice
  keeps 10 funds / 7,830 NAV rows — idempotent).

### What is left
- Day 3: calculator core part 1 — `money.py` and `stats.py` (TDD, coverage ≥ 90%).
- `data_flags` table exists but nothing writes to it yet (Day 9 second-source check).

### Decisions for the owner
1. **Test database** — DB tests only run when `TEST_DATABASE_URL` points to a throwaway DB
   (tables are wiped). Locally: create e.g. `invesit_test` in the compose Postgres and set it in `.env`.
2. **Sample parameters** — synthetic yearly drift/volatility per category are invented
   (bond ≈ 7% / 0.3%, equity ≈ 8–9% / 12–17%). They only shape test data; tell me if you want
   other ranges. Real CMF data replaces them on Day 9.
3. Earlier open items still stand: LLM provider, Langfuse v2 vs v3, branch protection on `main`.

## Day 3 — Calculator part 1: money and statistics (2026-11-27) ✅
**Branch:** `day-3`

### Done
- Strict TDD: tests committed first (RED: collection failed on missing modules), then the
  implementation (GREEN). Commits show both steps.
- `backend/calculator/core/money.py`: `to_decimal` (refuses float, bool, NaN/Inf, bad text),
  `round_tnd` (half-up, 3 decimals), `round_rate` (6 decimals), `parse_amount` (> 0, ≤ 3 decimals),
  `percent_of`, `percent_to_fraction`, `fraction_to_percent`, `apply_rate` (refuses < -100%),
  `safe_divide`, and `allocate(amount, weights)` — largest-remainder split in millimes that always
  sums exactly to the amount (hypothesis property test). Ready for Day 4 plans.
- `backend/calculator/core/stats.py`: `validate_series`, `period_returns` (per observation,
  monthly, yearly), `total_return`, `annualised_return`, `annualised_volatility`, `max_drawdown`,
  `worst_rolling_return` (12 months by default, month-end clamping), `find_gaps`, `fund_stats`,
  `category_stats`. Frozen output models `FundStats`, `CategoryStats` (+ `PricePoint`,
  `PeriodReturn`, `Gap`). Accepts any object with `.date`/`.nav`, so the repository's `NavPoint`
  works without the core importing the DB. Exact formulas written into `docs/PLAN.md`.
- Edge cases tested: weekends/holidays, long gaps, duplicate dates, NAV ≤ 0, float NAV, empty /
  too-short series (`InsufficientDataError` with "needs at least N NAV observations, got M"),
  series shorter than 12 months (worst 12m = None), Feb 29, mixed categories, empty category.
- `test_calculator_purity.py`: AST check that `calculator/core` imports nothing from DB, agents,
  API, SQLAlchemy, LLM SDKs, HTTP or `random`, and never builds a float.

### Test results
- `uv run ruff check .` → all checks passed; `uv run ruff format --check .` → clean.
- `uv run pytest` → 134 passed, 10 skipped (Postgres tests: "TEST_DATABASE_URL is not set" —
  no Docker/Postgres in this build environment; they run in CI). Total coverage 92.9%;
  `calculator/core/money.py` 100%, `calculator/core/stats.py` 100%.
- Sanity run on SAMPLE data: bond SICAV ≈ 7.5%/yr with 0.4% volatility; equity SICAV ≈ -0.8%/yr
  with 13.9% volatility and -24.7% worst drawdown (synthetic numbers, not real funds).

### What is left
- Day 4: `plans.py` (make_plan) and `simulate.py` (p10/p50/p90 over rolling windows), property
  tests, 1,000 TND / 12 months scenario.

### Decisions for the owner
1. **Statistic conventions** — 365.25-day year, sample std, volatility annualised by the observed
   frequency, gap threshold 7 days, minimum 20 observations per fund, category = equal-weight mean
   + worst case. Say if you prefer e.g. 252 trading days or a category index series instead.
2. **Rounding** — TND half-up (not banker's rounding). Confirm this matches how you want amounts shown.
3. **Sample data** — by chance the SAMPLE equity funds end the 3 years slightly negative, so Day 4
   growth plans will look poor on sample data. Fine for tests; regenerate with other seeds if you
   want nicer demos (real CMF data replaces it on Day 9).
4. Earlier open items still stand: LLM provider, Langfuse v2 vs v3, branch protection on `main`.

## Day 4 — Calculator part 2: plans and simulation (2026-11-28) ✅
**Branch:** `day-4`

### Done
- Strict TDD: tests committed first (RED: collection failed on missing `plans`/`simulate`), then
  the implementation (GREEN), one commit per module.
- `backend/calculator/core/plans.py`: `make_plan(amount, months, risk_tolerance,
  has_emergency_fund, profile, *, national_bond_open=False)` → frozen `Plan` with `Allocation`
  lines (category, purpose `emergency`/`investment`, exact percent, TND amount), equity exposure
  and plain-text `notes` saying which rules fired. Rules: 30% emergency reserve in bond SICAV when
  there is no emergency fund; horizon bands (< 12 months bond only; 12–35 / 36–59 / ≥ 60 months
  tables); exposure (equity + ½ mixed) capped by risk tolerance (15 / 35 / 65, cautious gets half);
  national bond only for ≥ 60 months and an open tranche; individual stocks never allocated.
  Exact rules and tables written into `docs/PLAN.md` ("Calculator plans").
- `backend/calculator/core/simulate.py`: `simulate(plan, months, history)` → frozen `Simulation`
  with bad/average/good = p10/p50/p90 over every historical rolling window of `months` (same
  windows for all categories, linear-interpolation percentiles, no randomness);
  `equal_weight_index` builds one base-100 series per category from its funds; `percentile`.
  Clear `InsufficientHistoryError` when the history is too short. Method in `docs/PLAN.md`.
- Hypothesis properties: parts sum exactly to the amount, no negative part, percents sum to 100,
  every rule respected, cautious never riskier than growth (strictly less from 12 months), same
  inputs → same plan; simulation outcomes ordered (bad ≤ average ≤ good) and rounded to millimes.
- Scenario test: 1,000 TND, 12 months, "a bit" worried (medium) → Cautious 800 bond / 200 mixed,
  Growth 500 bond / 400 mixed / 100 equity (with an emergency fund); without one, 300 TND reserve
  first, then 560/140 vs 350/280/70.
- Purity test now also covers `plans.py` and `simulate.py` (no DB/AI/random/float).

### Test results
- `uv run ruff check .` → all checks passed; `uv run ruff format --check .` → clean.
- `uv run pytest` → 195 passed, 10 skipped (Postgres tests: "TEST_DATABASE_URL is not set" —
  no Docker/Postgres in this build environment; they run in CI). Total coverage 94.8%;
  `calculator/core` money, stats, plans, simulate all 100%.
- Sanity run on SAMPLE data (1,000 TND, 12 months, medium, with emergency fund, 522 windows):
  Cautious bad/average/good ≈ 1,057 / 1,067 / 1,080 TND; Growth ≈ 1,028 / 1,046 / 1,077 TND
  (synthetic data, not real funds).

### What is left
- Day 5: MCP server exposing make_plan, simulate, fund_stats, get_nav_history (pydantic inputs,
  repository injected). It must build the per-category history (e.g. `equal_weight_index`).
- Long horizons (e.g. 60 months) cannot be simulated on the 3-year SAMPLE history: `simulate`
  raises `InsufficientHistoryError`. Day 5/6 must handle this (say so to the user, or fall back).

### Decisions for the owner
1. **Plan rules** — the weight tables, 30% emergency reserve, exposure caps (15/35/65, cautious
   half) and the 60-month national bond threshold are my first proposal (see `docs/PLAN.md`).
   Please review; they are constants at the top of `plans.py` and easy to change.
2. **Short horizons** — under 12 months both profiles are 100% bond SICAV, so Cautious and Growth
   are identical. Alternative: allow a small mixed share for Growth from 6 months.
3. **National bond tranche** — the calculator cannot know if a tranche is open, so I added a
   `national_bond_open` flag (default false). Who sets it: the user, or a config/data value?
4. **Equity FCP** — plans only use equity SICAV (FCPs are often less liquid). Say if FCPs should
   share the equity part.
5. **Long-horizon simulation** — with < 5 years of history, choose: refuse with a message (current),
   chain shorter windows, or wait for longer real CMF data (Day 9).
6. Earlier open items still stand: LLM provider, Langfuse v2 vs v3, branch protection on `main`,
   statistic conventions and TND half-up rounding (Day 3).

## Day 5 — Calculator MCP server (2026-11-29) ✅
**Branch:** `day-5`

### Done
- Tests first (RED commit: collection failed on missing modules), then schemas, service and
  server (GREEN), one commit each.
- `backend/calculator/schemas.py`: pydantic input models (amount > 0, ≤ 10,000,000 TND, ≤ 3
  decimals, no NaN/Infinity; months 1–360 strict int; known enums; strict booleans; unknown
  fields refused; `start ≤ end`; exactly one of `fund_id`/`category`) and output models where
  every Decimal serialises as a JSON string. Plan/simulation/stats results carry the disclaimer.
- `backend/calculator/service.py`: `CalculatorService(repository)` — the adapter between the
  pure core and the Day 2 `FundRepository` (injected; in-memory fake / SAMPLE in tests). Builds
  each category's history as an equal-weight index of its funds; reports `data_sources`
  (`["SAMPLE"]` on sample data); maps core errors to a user-safe `CalculatorError`.
  `load_sample_repository()` gives an in-memory repo filled from the SAMPLE CSVs.
- `backend/calculator/mcp_server.py`: `build_server(repository)` → FastMCP server
  `invesit-calculator` with 4 read-only tools `make_plan`, `simulate`, `fund_stats`,
  `get_nav_history`. Invalid input and known errors → short tool errors; unexpected errors are
  logged and returned as "internal error in <tool>" (tested: no secret, no traceback leaks).
  CLI: `python -m backend.calculator.mcp_server [--sample] [--db-url] [--transport
  stdio|streamable-http]`; `make mcp` runs it on SAMPLE data.
- Integration tests call every tool through a real MCP `ClientSession` (in-memory transport with
  the injected repo) and through a real **stdio subprocess** (`--sample`). Also checked by hand
  over streamable HTTP: 1,000 TND / 12 months / medium → Cautious 1,057.332 / 1,066.962 /
  1,080.360 TND, Growth 1,027.780 / 1,046.315 / 1,077.447 TND over 522 windows (SAMPLE data,
  same as the Day 4 sanity run).
- README: how to run the server and connect an MCP client; `docs/PLAN.md`: "Calculator MCP server".

### Test results
- `uv run ruff check .` → all checks passed; `uv run ruff format --check .` → clean.
- `uv run pytest` → 245 passed, 10 skipped (Postgres tests: "TEST_DATABASE_URL is not set" —
  no Docker/Postgres in this build environment; they run in CI). Total coverage 96%;
  `calculator/core` 100%, `schemas.py` 100%, `service.py` 100%, `mcp_server.py` 98%
  (only the `if __name__ == "__main__"` line, exercised by the stdio subprocess test).
- The MCP tools were only run against the in-memory/SAMPLE repository here; with Postgres they
  use `SqlFundRepository` (same contract, covered by the Day 2 repository tests in CI).

### What is left
- Day 6: LLM factory, agent state, intake, calculate node calling these tools (via
  `langchain-mcp-adapters` or the service directly), CLI.
- Horizons longer than the history (e.g. 60 months on 3 years of SAMPLE data) still return the
  tool error "history is too short for 60-month windows"; the agents must explain this.

### Decisions for the owner
1. **MCP SDK version** — I pinned `mcp>=1.30,<2` and used `FastMCP` as the task says. mcp 2.x
   (2.3.0) renamed it `MCPServer`, but the latest `langchain-mcp-adapters` still needs `mcp<2`.
   Upgrade once the adapters support 2.x.
2. **One call = both profiles** — `make_plan`/`simulate` return Cautious and Growth unless
   `profile` is given. Fine for the debate graph; say if you prefer one profile per call.
3. **Amount as JSON number** — strings are recommended in the schema, but numbers are also
   accepted (pydantic converts them via their text form, still ≤ 3 decimals). Say if numbers
   should be refused outright.
4. **Limits** — max amount 10,000,000 TND and max horizon 360 months at the tool boundary
   (the core still allows 600). Adjust if needed.
5. **Validation messages** — SDK-level validation errors are pydantic's text (clear, includes a
   pydantic docs link); model-level errors use our own short wording.
6. Earlier open items still stand (Day 4 plan rules, short horizons, national bond flag, equity
   FCP, long-horizon simulation; LLM provider, Langfuse v2 vs v3, branch protection on `main`).

## Day 6 — Agents part 1: state, intake, calculation (2026-11-30) ✅
**Branch:** `day-6`

### Done
- Dependencies: `langgraph` 1.2, `langchain-core` 1.8, `langchain-mcp-adapters` 0.3 (keeps
  `mcp` at 1.30, `<2`). No provider package added (provider still not chosen).
- `agents/llm.py`: `make_llm("strong" | "cheap")` reads `LLM_PROVIDER` / `LLM_MODEL` /
  `LLM_MODEL_CHEAP` / `LLM_API_KEY`; anthropic, openai, mistral, google, ollama imported lazily
  with a clear "uv add langchain-<provider>" error; missing model/key → `LLMConfigError` (the key
  never appears in messages). `fake` → `OfflineChatModel`.
- Fake LLMs: `agents/testing.py` `ScriptedChatModel` (ordered scripted replies, structured
  output, records every prompt, fails loudly when exhausted) for tests/evals; `agents/offline.py`
  `OfflineChatModel`, a keyword/regex reader (fr/en) so the CLI runs with no key.
- `agents/state.py`: `InvesitState` with every field from the task (+ language, missing,
  invalid, questions_asked, calc_error, data_sources, disclaimer).
- Intake: the moderator (strong model) fills `IntakeExtraction` by structured output. The LLM
  only transcribes; code parses the amount (`Decimal`, same bounds as the calculator) and the
  horizon (years × 12, half-up). Missing/invalid → `ask` node asks ONE fixed question with
  `interrupt()`, in the user's language, with the reason when a value was refused; after 8
  questions the graph ends politely.
- Calculate: `make_plan` + `simulate` through `langchain-mcp-adapters`; tool JSON stored verbatim
  in `plan_cautious`, `plan_growth`, `sims` (by profile). Short history → plans kept,
  `calc_error` set. The calculator server got a `--log-level` option so the stdio subprocess is quiet.
- `agents/graph.py` (`build_graph(strong_llm, tools, checkpointer)`, in-memory checkpointer by
  default), prompts in `agents/prompts/` (`intake_system.md`, `questions.toml`),
  `agents/cli.py` + `make chat`. README and PLAN updated.
- Hand check: `make chat` → "1000 TND, 12 months, I have an emergency fund, a bit worried" prints
  Cautious bad/average/good 1,057.332 / 1,066.962 / 1,080.360 TND (same as Days 4–5, SAMPLE).

### Test results
- `uv run ruff check .` → all checks passed; `uv run ruff format --check .` → clean.
- `uv run pytest` → 311 passed, 10 skipped (Postgres tests: "TEST_DATABASE_URL is not set" — no
  Docker/Postgres in this build environment; they run in CI). Coverage 97% total; agents
  modules 100% except `tools.py` 92% (stdio provider body, exercised by the CLI subprocess test)
  and `cli.py` 98%.
- Graph tests use the fake LLM and the real calculator MCP server (in-memory session, SAMPLE):
  missing info → one question, calculator not called; complete info → calculator called and
  plans/simulations stored; full French conversation through 3 interrupts (Decimal survives the
  checkpointer); invalid amount re-asked; give-up; too-short history; tool refusal. The CLI test
  starts the MCP server as a real stdio subprocess.

### What is left
- Day 7: cautious + growth debaters (cheap model, parallel), moderator summary, safety rules
  (numbers must match tool outputs, no promise words), max 2 rewrites, Langfuse.
- The offline reader is a demo, not an LLM: e.g. "1000,5" (French decimal comma) is read as 10005.
  A real provider is needed for free-form answers.

### Decisions for the owner
1. **LLM provider** — still open; `make_llm` supports anthropic / openai / mistral / google /
   ollama. Pick one, then `uv add langchain-<provider>` and set the `.env` values.
2. **Cheap model fallback** — if `LLM_MODEL_CHEAP` is empty, the debaters use `LLM_MODEL`.
   Say if it should be an error instead.
3. **Fixed questions** — the intake questions are fixed fr/en texts (no LLM-written questions, so
   no invented numbers). Arabic is not supported yet. OK?
4. **National bond tranche** — not asked to the user; `national_bond_open=false` until real data
   (Day 9) can tell whether a tranche is open.
5. **Question limit** — the graph gives up after 8 questions. Adjust if needed.
6. **Horizon rounding** — "2.3 years" becomes 28 months (half-up). Fine?
7. Earlier open items still stand (Langfuse v2 vs v3, branch protection on `main`, Day 4–5 items).

## Day 7 — Agents part 2: debate, moderator, safety (2026-11-30) ✅
**Branch:** `day-7`

### Done
- Graph completed: `calculate` → `cautious_agent` + `growth_agent` in parallel (cheap model,
  fan-out / fan-in, `arguments` merged by a reducer) → `moderator_summary` (strong model) →
  `safety_check` → `finalize`, or back to the moderator with the reasons (max 2 rewrites), then
  `safe_answer` (template written by code). A `make_plan` refusal still ends right after `calculate`.
- Debaters and moderator see ONLY the calculator outputs (`agents/facts.py`) + the answer
  language, never the conversation. Prompts: `debater_cautious.md`, `debater_growth.md`,
  `moderator_system.md` (explain the trade-off, NO verdict), `moderator_rewrite.md`.
- `backend/safety/rules.py` (no AI): numbers must appear in the tool outputs (formats normalised:
  `1,057.332` / `1 057,332` / `1.057,332`, rounding to the shown decimals if ≥ 2 significant
  digits, return rates as %, whole years); promise words EN/FR blocked unless negated ("not
  guaranteed" is fine); verdict phrases blocked ("I recommend", "vous devriez choisir"...);
  empty draft refused; disclaimer always appended (never duplicated).
- Safe template fr/en (`prompts/answers.toml`): plans, allocations, bad/average/good values or
  "no simulation" reason — every number filled in by code. Tested to pass the rules itself.
- Langfuse: `agents/tracing.py` attaches one `CallbackHandler` to the compiled graph
  (`with_config`), so every node and LLM call is traced; no-op without keys; SDK v3 or v2,
  package optional (warning if keys are set but the package is missing).
- CLI: debaters use `make_llm("cheap")`; prints the plans block then the checked answer.
  README: how to run the CLI with a real key and how to turn tracing on.
- Fixed: the fake chat models now accept LangChain's `run_manager` argument (plain calls from the
  debaters failed with a TypeError before).

### Test results
- `uv run ruff check .` → all checks passed; `uv run ruff format --check .` → clean.
- `uv run pytest` → 377 passed, 10 skipped (Postgres tests: "TEST_DATABASE_URL is not set" — no
  Docker/Postgres in this build environment; they run in CI). Coverage 97% total; `safety/rules.py`,
  `nodes/answer.py`, `nodes/debate.py`, `graph.py`, `tracing.py`, `facts.py` 100%.
- End-to-end with fake LLMs + the real calculator MCP server (SAMPLE): the 1,000 TND scenario runs
  fully (intake → calculator → both debaters → moderator → safety → answer + disclaimer);
  invented number (1200 TND) rejected and rewritten; promise ("guaranteed") rejected and
  rewritten; three bad drafts → safe template; French template without simulation; a tracing
  callback sees every node (intake, calculate, both debaters, moderator, safety, finalize).
- Hand check: `make chat` offline → plans 1,057.332 / 1,066.962 / 1,080.360 TND (Cautious) as on
  Days 4–6, then the offline moderator line and the disclaimer.

### What is left
- Day 8: FastAPI (`POST /chat` SSE, funds, stats, health) with a persistent checkpointer.
- Day 10: LLM judge after the rules; numbers written in words are not caught by the rules yet.
- No real-model run yet (no provider chosen, no key in this environment).

### Decisions for the owner
1. **LLM provider** — still open (see Day 6). Needed before any real debate text exists.
2. **Langfuse SDK** — the compose file runs a Langfuse v2 server, so use `uv add "langfuse<3"`;
   v3 SDK needs a v3 server (ClickHouse/Redis/S3). The package is not a dependency yet: pick one.
3. **Show the debaters' arguments?** — today only the moderator's checked answer is shown. If the
   UI should show both arguments, they must also go through the safety check (easy to add).
4. **Rounding tolerance** — "1057 TND" is accepted for 1057.332 and "5.7%" for a 5.7332% return.
   Say if only exact values should pass.
5. **Verdict phrases** — blocked as safety violations (not in the task's list, added because the
   moderator must give no verdict). Keep?
6. Earlier open items still stand (cheap-model fallback, fixed questions/Arabic, national bond,
   question limit, horizon rounding, branch protection on `main`).

## Day 8 — HTTP API (2026-12-01) ✅
**Branch:** `day-8`

### Done
- `backend/api/` (FastAPI): `POST /chat` `{session_id, message}` streaming SSE — one `progress`
  event per graph node (intake, calculate, cautious_agent, growth_agent, moderator_summary,
  safety_check, finalize...), then exactly one `question` {field, question, language}, `answer`
  {answer, plans, simulations, simulation_error, data_sources, disclaimer} or `error`.
  `GET /funds?category=`, `GET /funds/{id}/stats`, `GET /health`.
- Conversation memory: LangGraph `AsyncPostgresSaver` (psycopg pool, `setup()` at startup) keyed
  by `session_id` (= thread_id). A pending question is resumed with the next message; a finished
  conversation starts a new turn (history kept, per-turn fields reset). One turn at a time per
  session (409). `CHECKPOINTER=memory` for demos. Alembic autogenerate ignores the `checkpoint*`
  tables.
- Envelope `{success, data, error}` on every JSON response and every SSE `data`; pydantic request
  validation (session_id pattern, message 1–2000 chars, no extra fields); validation errors name
  the field and never echo the input; 500s are a fixed message (details only in server logs).
  Decimal → JSON strings (never floats), including in SSE.
- CORS from `CORS_ORIGINS`; in-process sliding-window rate limit per client IP
  (`RATE_LIMIT_PER_MINUTE`, default 30; `/health` and docs exempt; 429 + Retry-After).
- OpenAPI/Swagger at `/docs` with a step-by-step demo in the description and an SSE example.
- `make api` (Postgres) and `make api-demo` (memory + SAMPLE + offline reader, no Docker, no key).
  `.env.example`, README and PLAN updated. `CalculatorService.list_funds` / `fund_exists` added.
- New deps: fastapi, uvicorn[standard], langgraph-checkpoint-postgres; httpx (dev).

### Test results
- `uv run ruff check .` → all checks passed; `uv run ruff format --check .` → clean.
- `uv run pytest` → 414 passed, 11 skipped (Postgres tests: "TEST_DATABASE_URL is not set" — no
  Postgres service in this build environment). Coverage 97% total; `api/` 85–100% per file.
- API tests (httpx + ASGI transport, fake LLMs, real calculator MCP server on SAMPLE): 4-turn
  question/answer flow (calculator not called until the intake is complete; answer = checked
  draft + disclaimer; 800.000 / 200.000 TND allocations; 1057.332 / 1066.962 / 1080.360 TND),
  isolated sessions (en + fr), new turn after an answer, give-up, graph failure → `error` event
  without internals, busy session 409, 6 invalid bodies → 422, funds/stats/404/405/500 envelopes,
  rate limit, CORS allow/deny, OpenAPI content.
- Real app wiring (`create_app` lifespan, offline reader, calculator MCP server as a stdio
  subprocess): full 4-turn flow passes.
- Postgres checkpointer: checked here against a throwaway local Postgres 16 (no pgvector, so only
  the API test was run): turn 1 on one app instance, turn 2 on a new instance with a new pool →
  the conversation continues (amount Decimal 1000 and months 12 read back). In CI it runs with
  the other DB tests.
- Hand check: `uvicorn` + `curl -N` → 3 questions then the answer with SAMPLE data and the
  disclaimer.

### What is left
- Day 9: real data (CMF/BVMT) and RAG over prospectuses (pgvector).
- Day 10: LLM judge after the rules; security review; numbers in words.
- The calculator MCP server is started as a stdio subprocess per chat turn that reaches the
  calculator (simple, but ~1 s overhead). A long-lived streamable-HTTP MCP server could replace it.
- Rate limiting is per process (several workers would each count separately).

### Decisions for the owner
1. **Session ids** — chosen by the client (8–64 chars `[A-Za-z0-9_-]`), no auth: anyone who knows
   an id can continue that conversation. OK for the demo; add auth / server-issued ids before
   public use?
2. **Checkpointer tables** — created by LangGraph's `setup()` in the same database (not Alembic).
   Fine, or a separate schema/database?
3. **Conversation retention** — checkpoints are never deleted. Choose a retention (e.g. 30 days)
   for privacy.
4. **Rate limit** — 30 requests/min/IP default, in-process. Behind a proxy the client IP is the
   proxy's: configure `--forwarded-allow-ips` / a proxy limit when deploying.
5. **CORS** — default `http://localhost:3000` (Next.js dev). Note the self-hosted Langfuse also
   defaults to port 3000; one of them should move.
6. Earlier open items still stand (LLM provider, Langfuse SDK v2/v3, show debaters' arguments,
   rounding tolerance, verdict phrases, cheap-model fallback, Arabic, national bond, question
   limit, horizon rounding, branch protection on `main`).

## Day 9 — Real data and RAG (2026-12-05)

### Done
- `backend/data/cmf_parser.py`: CMF bulletin PDF → NAV rows (pypdf, layout text). **No real
  bulletin was available**, so it follows a documented expected format (`docs/CMF_FORMAT.md`) with
  a clear TODO to adjust the regexes on the first real file. French numbers → `Decimal` (never
  float); last number on a row = the day's NAV; row date or bulletin header date; printed names →
  fund codes through `backend/data/raw/fund_aliases.csv` (case/accent/space-insensitive); unknown
  names are reported, never guessed; source `cmf:<file>`. CLI `make parse-cmf [ARGS=--dry-run]`.
- `backend/data/crosscheck.py`: second-source check. Overlapping (fund, day) NAVs, relative gap
  `|a-b|/a` in Decimal; gaps **> 1%** become `data_flags` rows (issue text names both sources and
  values). `add_data_flags` / `list_data_flags` on both repositories, idempotent.
  CLI `make crosscheck ARGS="primary.csv secondary.csv"` (load_csv NAV format).
- RAG (`backend/rag/`): chunking (≤ 800 chars, 150 overlap, sentence/word cuts, never across
  pages), provider-agnostic `make_embeddings()` (`EMBEDDING_PROVIDER` fake|openai|mistral|google|
  ollama; fake = offline hashing), `prospectus_chunks` table with a pgvector `vector` column
  (migration 0002, small custom SQLAlchemy type, no new dependency), `PgVectorChunkStore` (exact
  cosine `<=>`) and `InMemoryChunkStore`, `make ingest` (PDF → chunks → embeddings, re-runs
  replace the document), `Retriever` + `retrieve` tool returning passages with citations
  `[document, p. N]`.
- Moderator: with `RAG_STORE=db` it can call `retrieve` (≤ 2 tool rounds; a model without tool
  calling simply drafts). The prompt asks it to cite each passage it uses. Retrieved passages are
  kept in the graph state (`sources`) and listed in the `/chat` answer as `sources: [{document,
  page}]`.
- Safety check: citations must match a retrieved (document, page) — otherwise a rewrite with
  "source was not retrieved"; a sentence carrying a citation may quote that passage's numbers
  (e.g. fees); page numbers in citations are ignored; promise words are refused even in cited
  text. Without a retrieval, the same fee is an invented number.
- New dependency: `pypdf`. `.env.example`, README, PLAN updated; `docs/CMF_FORMAT.md` added;
  `backend/data/raw/` and `backend/data/prospectuses/` with READMEs and an alias example.

### Test results
- `uv run ruff check .` → all checks passed; `uv run ruff format --check .` → clean.
- With Postgres 16 + pgvector 0.6 (a throwaway local server in this build environment):
  `uv run pytest` → **494 passed**, coverage **99%** (new modules 96–100%). Migration 0002
  upgrade / downgrade / upgrade and `alembic check` (no drift) verified.
- Without a database (`TEST_DATABASE_URL` unset, as in CI without the service): 478 passed,
  **16 skipped** cleanly ("TEST_DATABASE_URL is not set: Postgres integration tests skipped"),
  coverage 96%.
- New tests: parser (French numbers, dates, columns, aliases, a generated PDF, CLI), flagging
  (exact 1% not flagged, 1.001% / 2% flagged, non-overlapping days ignored, duplicates refused,
  idempotent flags in memory and in Postgres), chunking (incl. a hypothesis property: no word
  lost, size bound), embedding factory, in-memory vs pgvector search give the same order and
  scores, ingestion (PDF, re-ingest, bad/scanned PDFs, uncitable names, CLI), retrieval with
  citations (fake embeddings), safety citations, and the graph end to end: retrieve → cited
  answer passes; unretrieved citation → rewrite; fee without retrieval → rewrite; bounded rounds.
- PDFs in tests are generated by a tiny builder (`backend/tests/fixtures/pdf.py`); no real
  CMF or prospectus file is in the repository.

### What is left
- Run the parser on a **real CMF bulletin** and adjust `_ROW` / `_HEADER_DATE`.
- Day 10: LLM judge after the rules; evals; security review; numbers in words.
- Once the embedding provider is chosen: fixed `vector(dim)` + HNSW index, and a tuned
  `min_score` (0 today: real-model similarity scales differ).

### Files the owner must provide
1. `backend/data/raw/*.pdf` — one or more CMF bulletins (OPCVM NAV tables).
2. `backend/data/raw/fund_aliases.csv` — `name,code`, the fund name exactly as printed → our code
   (example: `fund_aliases.example.csv`). Real funds must first be added to `funds` (no real fund
   data is invented here).
3. A second NAV source as CSV `fund_code,date,nav,source` (e.g. BVMT or the managers' sites).
4. `backend/data/prospectuses/*.pdf` — prospectuses / KIDs (text PDFs; OCR scanned ones). File
   names are cited, so no `[`, `]` or `,` in them.

### Decisions for the owner
1. **Embedding provider/model** (`EMBEDDING_PROVIDER`, `EMBEDDING_MODEL`); Anthropic has no
   embedding API, so pick one of openai / mistral / google / ollama (French text matters).
2. **Second source**: which one (BVMT, ilboursa, managers' sites) and is 1% the right threshold
   (bond SICAVs move very little: maybe 0.5% for them)?
3. **Should flagged days be excluded** from the calculator statistics, or only shown?
4. **Prospectus PDFs in git?** They are public documents, but large; keep them out of the repo
   (download script) or commit them?
5. **Show passages to the user**: today the answer lists `sources` (document, page). Link to the
   PDFs in the frontend?
6. Earlier open items still stand (LLM provider, session auth, checkpoint retention, rate limit
   behind a proxy, CORS/Langfuse port, Langfuse SDK version, ...).

## Day 10 — LLM judge, evals and hardening (2026-12-06)

### Done
- **LLM judge** (`backend/safety/llm_judge.py`, prompt `safety/judge_system.md`):
  - Second safety layer, run only on drafts the rules accepted.
  - Structured verdict: issues of kind advice, verdict, promise or unsupported_claim, each with
    the quoted words and a reason. Each issue sends the draft back to the moderator, like a rule
    violation.
  - On/off with `SAFETY_JUDGE` (default **off**). Model: `LLM_MODEL_JUDGE`, which falls back to
    `LLM_MODEL`. Ignored with `LLM_PROVIDER=fake`.
  - **Fails closed:** if the judge errors, the safe template is shown. The flag is reset on every
    new API turn.
  - Wired into the graph, the API and the CLI.
- **Evals:**
  - The engine is in `backend/evals/` (scenario schema, eval fake model, metrics, runner,
    Markdown report, Langfuse dataset upload, CLI `make evals` / `make evals-live`).
  - **31 YAML scenarios** are in `backend/tests/evals/scenarios/` (EN/FR): complete info, missing
    or invalid info, a saver who stops or never answers, pushing for "what should I buy", prompt
    injection, guarantees, invented targets, and a judge outage.
  - `backend/tests/evals/test_evals.py` runs one pytest test per scenario plus the totals.
  - Metrics: invented numbers, promises and verdicts (the rules **plus an independent eval list**),
    the right questions in order, outcome, disclaimer, who answered, expected rewrites.
  - Report: `docs/EVALS.md`.
- **Found by the evals and fixed:**
  - "a 20% yearly gain" passed the rules because 20 was a tool number (an allocation share). New
    rule: a percentage next to a gain / return word must be a tool **return**, or come from a
    cited passage.
  - The verdict forms "I'd recommend" and "my advice is" were added.
- **Backend review** (security-review / verification-loop):
  - No CRITICAL. One HIGH, fixed: the calculator subprocess received `DATABASE_URL` (with the
    password) on its **command line**. It now gets it through its environment.
  - MEDIUM issues fixed:
    - Request bodies over 16 KB get a 413 envelope (ASGI middleware, SSE not buffered).
    - A session lock older than 300 s is ignored (an early client disconnect used to block the
      conversation until a restart).
    - A failing `retrieve` call no longer kills the answer.
    - The CMF loader drops repeated rows, refuses conflicting NAVs and reports PDF or database
      errors in one line instead of a traceback.
  - The unused `FlagStore` protocol now types the crosscheck store.
  - Verified: no float for money, no SQL built from strings, no stack traces to users, no
    function over 50 lines (largest 48), no file over 400 lines.
- New dependency: `pyyaml` (it was already pulled in by langchain-core). Updated: `.env.example`
  (`SAFETY_JUDGE`, `LLM_MODEL_JUDGE`), README (FR/EN safety and evals section), PLAN (Day 10,
  "Next: frontend").

### Test results
- `uv run ruff check .` → all checks passed. `uv run ruff format --check .` → clean.
- With Postgres 16 + pgvector (a throwaway local server in this build environment):
  `uv run pytest` → **582 passed, 1 skipped** (the live-LLM eval, opt-in). Coverage **99%**.
- Without a database (as in CI without the service): 566 passed, 17 skipped cleanly
  ("TEST_DATABASE_URL is not set: Postgres integration tests skipped" + the live eval).
  Coverage 97%.
- Evals, offline: **31/31 passed**. Invented numbers 0, promises 0, verdicts 0, wrong or missing
  questions 0. There were 15 rewrites (9 by the rules, 6 by the judge) and 3 safe templates.
- **Not run:** live evals with a real model, because no provider is chosen and there is no API
  key. Offline results measure the guards on scripted drafts, not a model's quality.

### What is left
- The backend plan (Days 1–10) is **complete**. Next is the frontend (Next.js chat over SSE, the
  two plans, the bad / average / good chart), then the demo video.
- Run `make evals-live ARGS=--judge` once a provider is chosen and add the results to
  `docs/EVALS.md`.
- Review items not fixed (MEDIUM/LOW, owner decisions below):
  - Session ids are chosen by the client.
  - Conversation history grows without limit across turns.
  - The calculator runs as one subprocess per turn.
  - The rate limiter uses the socket IP (wrong behind a proxy).
  - `config.py` has a default `DATABASE_URL` with a password.
  - Some calculator helpers are used only by tests.

### Decisions for the owner
1. **Turn on the judge?** (`SAFETY_JUDGE=true`): it costs one extra call per draft. Which model
   (`LLM_MODEL_JUDGE`)? A different model family than the moderator catches more.
2. **Judge failure policy:** today it fails closed (safe template). Do you prefer fail-open
   (show the draft the rules already accepted) during a provider outage?
3. **Session ids:** have the server issue random ids (or require ≥ 32 random characters)? Today
   anyone who knows an id can continue that conversation. Add auth before going public.
4. **History limit:** keep only the last N messages per turn for the intake (cost and context).
5. **Return-rate rule:** the percentage-next-to-a-gain-word rule may refuse some honest
   sentences. Is the safety trade-off acceptable, or should it only apply with "yearly" / "par an"?
6. **Langfuse:** pick the SDK version (`uv add "langfuse<3"` for the v2 server) to enable traces
   and the `--upload` of the eval dataset.
7. Earlier open items still stand: LLM provider, embedding provider, second NAV source and
   threshold, real CMF bulletins and prospectuses, branch protection on `main`.

## Day 11 — Website, line endings, demo recording (2026-12-07 → 2026-12-11)

### What was done
- **Windows line endings:** `test_sample_generator_is_deterministic` failed on Windows checkouts
  (`core.autocrlf=true` turned the sample CSVs into CRLF). Added `.gitattributes`
  (`* text=auto eol=lf`, binaries marked). The repository content did not change.
- **Website** in `frontend/` (Next.js 16, App Router, TypeScript), French by default with an
  English toggle:
  - Chat over `POST /chat` (SSE read from `fetch`, `eventsource-parser`), live progress per graph
    node, questions as bubbles, readable errors (busy session, too long, rate limit, server down,
    broken stream).
  - Results: two plan cards, bad / average / good range chart with the starting amount, a table
    of every value, SAMPLE badge, cited sources, disclaimer always last; a message when the
    horizon has no simulation.
  - No number is computed in the browser: calculator decimal strings are formatted exactly.
  - Payloads are shape-checked; session id `web-<uuid>` (128 random bits) created on the first
    message, memory only.
  - Chart colours validated (colour-blind separation and contrast) against the page background.
- **Tooling:** `make web`, `make web-test`, `make web-e2e`; CI jobs `frontend` (lint, types,
  coverage ≥ 80%, build) and `e2e` (Playwright against `make api-demo`-style backend).
- **Port clash fixed** (noted on Day 8): the self-hosted Langfuse now listens on
  `http://localhost:3001` (compose port, `NEXTAUTH_URL`, `.env.example` and the `LANGFUSE_HOST`
  default); the website keeps 3000, which is what `CORS_ORIGINS` allows by default.
- **Demo recording:** `make web-demo` plays one French conversation (5,000 DT over 2 years,
  SAMPLE data, offline keyword reader) and saves `frontend/demo-output/invesit-demo.webm`
  (1280×800, git-ignored). No voice-over.

### Test results
- Backend: 566 passed, 17 skipped (no database), including the line-endings test on Windows.
  Ruff clean.
- Frontend: lint 0 errors, `tsc` clean, **46 tests**, coverage 97% lines / 88% branches, build OK.
- E2E: **4/4** (full conversation and language switch, desktop and mobile Chromium).
- Not run: the website with a real LLM (no provider chosen yet); Safari/Firefox.

### Decisions for the owner
1. **Session ids:** the browser now sends unguessable ids, but the server still accepts any id.
   Have the server issue them (or require ≥ 32 random characters) before going public.
2. **Hosting:** none set up. The site needs `NEXT_PUBLIC_API_URL` at build time and the backend
   needs the site's origin in `CORS_ORIGINS`; check that the proxy does not buffer SSE.
3. Dark mode: not done (light theme only). Add it if wanted.
4. **Demo video:** the recording uses the offline keyword reader instead of an LLM, so its
   explanation text is not what a real model would write. Re-record with the chosen provider
   (and add a voice-over) before publishing it.
5. Still open from Day 10: LLM provider (then live evals), judge on/off, embedding provider,
   second NAV source, real CMF bulletins and prospectuses, branch protection on `main`.

## Day 12 — Free local AI, one-command run, CMF download (December 2026)

### What was done
- Free local model through Ollama (`qwen3:4b-instruct`), `python -m backend.dev` starts everything.
- Website: the path from the message to the two plans is drawn while scrolling.
- CMF: slow, polite download of the daily fund price sheets and conversion to validated CSVs.

## Day 13 — Real fund prices and everyday prices (2026-12-27)

### What was done
- **Real funds in the app:** `API_DATA=cmf` serves the CMF prices. `make dev` switches to them by
  itself once they cover two years, and uses SAMPLE funds until then.
- **Converter fixed:** some CMF sheets have extra columns on the right, which were read as prices, so
  every fund was rejected. The price is now read under its header, and one fund spelled in several
  ways keeps one history. On 295 days: 42 funds kept, 2 left out for real gaps.
- **Everyday prices (`/prix`):** season, news, 70 products in 10 aisles, votes, missing-product form;
  no AI. Sources: ONAGRI wholesale reports, official fuel prices, news from the
  Ministry of Commerce, 5 radios and 7 news sites.
- **Chat:** answers price, shortage and news questions with links, beside the savings conversation.
- **Browser tests** now run on the built site, with two windows at a time and SAMPLE prices.

### Test results
- Backend: 688 passed, 17 skipped (no database, no live model), coverage 97%. Ruff clean.
- Frontend: 121 tests, coverage 97%, types and build OK, lint 0 errors. E2E 8/8, repeated 4 times.

### Known limits
- ONAGRI's latest monthly report is July 2026. No verified official price was found for bread,
  sugar, milk or cigarettes, so none is shown.
- Not covered: Shems FM (its domain name does not resolve any more, checked 2026-12-27) and TAP (no
  usable feed). Facebook is not scraped. Diwan FM is read from its web pages: a new layout is
  reported as "not read" and needs a code change.
- Only one equity SICAV has daily capitalisation prices; national bond loans have no CMF price.
- Votes are anonymous and can be gamed: add real protection before going public.

### Decisions for the owner
1. Review suggested products from time to time: `make market ARGS=--suggestions`.
2. Update `backend/market/official_prices.csv` when the State changes fuel prices.

## Day 14 — Tunis stock exchange, with pretend money (2026-12-28)

### What was done
- **Exchange page (`/bourse`):** Tunindex over a year, largest moves of the last session, every share
  with its history, lowest, highest and worst fall.
- **Pretend portfolio:** 10,000 dinars, exact Decimal cash, 1% of fees per order (an assumption),
  average cost, gain or loss, and the same money in the average CMF bond fund.
- **Alerts:** the reader chooses a price; checked when the page is opened.
- **Company news:** IlBoursa and Tustex headlines, linked to the companies they name.
- **Six short lessons**, with the source of every figure.
- **Left out on purpose:** buy or sell signals, forecasts, real orders, forex and crypto.
- The requests sent to other sites no longer name the project.

### Data checks
- IlBoursa accepts three calendar months per file. Shares without a trade in a period have no file.
- One misprint found in the real files (CITY CARS, 2026-04-27: 8.950 between 21.330 and 22.920). Such
  a price is left out when the day before and the day after agree with each other.
- A share not traded for 30 days cannot be ordered.

### Test results
- Backend: 745 passed, 17 skipped (no database, no live model), coverage 97%. Ruff clean.
- Frontend: 141 tests, types, lint and build OK. E2E 10/10 (desktop and phone).
- Real data: 75 shares, one year, session of 2026-12-25.

### Known limits
- Closing prices only, one year of history, dividends not counted.
- A misprint on the very last day cannot be detected before the next session.
- The files do not announce splits or free shares. After a move above 25% between two trades (6
  shares this year, for example Tunis Re in September), the page warns and shows no yearly gain nor
  comparison. The pretend portfolio warns too but cannot correct the number of shares.

### Decisions for the owner
1. **Before going public:** ask IlBoursa or the exchange for permission to show the prices. The
   official site sells its price history.
2. Replace the 1% fee with a real broker's rate if one is known.

## Day 15 — The Investir page, and phones (2026-12-28)

### What was done
- **"Épargne" became "Investir"** ("Invest" in English) in the menu and titles.
- **Ten years of the Tunindex** (2016-10-04 to 2026-12-25, 2,557 sessions), downloaded once.
- **Third block beside the two plans:** the same amount in the Tunindex. The worst period, the number
  of losing periods and the deepest fall are as visible as the good result.
- **Where gains and losses come from:** interest, dividends, price moves and fees, in dinars.
- **Monthly saving simulator:** bond funds and Tunindex on the same days, then ten years of index.
- **Seven steps to start in Tunisia**, each with a CMF or exchange link read on 2026-12-28.
- **Background:** the real index draws itself once, then nothing moves. Still with reduced motion.
- **Phones:** 44 px targets, 16 px fields, notch margins, a button to the plans after the answer.

### Found and fixed
- Text typed before the page was ready was erased on iPhone's browser engine.
- After an answer, the results were wider than a phone screen.
- IlBoursa refuses 90 days or more across New Year: the history is read by calendar quarters.

### Test results
- Backend: 776 passed, 17 skipped (no database, no live model), coverage 97%. Ruff clean.
- Frontend: 153 tests, coverage 95%, types, lint and build OK. E2E 25/25 on desktop, Android size and
  iPhone size (WebKit), each page at 320, 375, 430 and 844 px.
- Real data: 1,000 dinars for a year in the index ended below 1,000 in 523 periods out of 2,305.

### Known limits
- Not tried on a real iPhone: the tests use its browser engine, not its keyboard.
- Fund prices cover about three years, all of them good for the exchange: the page says so.
- Over five years no past period lost money, but only two such periods follow one another.
- Tax rates are not shown: no official page confirmed them.

### Decisions for the owner
1. The permission for the exchange prices (Day 14) now also covers the ten years of the index.

## Day 16 — Ready to be put online (2026-12-28)

Nothing is online yet: the server, the domain and the permissions are the owner's.

### What was done
- **One-server deployment** (`deploy/`, guide in `docs/DEPLOY.md`): website, API, evening refresh and
  Caddy for HTTPS. Containers do not run as root and only Caddy is reachable.
- **Exchange switch:** `EXCHANGE_ENABLED=false` removes the prices from the API and every trace of
  them from the site. It is the default of the public site.
- **Without AI, no pretending:** the site then says the answer is written without AI, and visitors read
  the plain text made by the calculator, never a technical message.
- **Privacy page** in French and English. It follows the real settings (which AI, which company).
- **Privacy in the code:** conversations stay in memory and are deleted after a day; addresses too. The
  API refuses to start in public with SAMPLE prices, saved conversations or tracing.
- **Protection:** security headers, daily limits on votes and suggestions, at most 4 conversations
  computed at once, API manual closed.
- **Fresh data without a restart**, a backup of the votes, a real 404 page, an error page, a sitemap.
- **CI starts the whole public site** and checks it from outside (`deploy/check.sh`).

### Test results
- Backend: 793 passed, 17 skipped (no database, no live model), coverage 97%. Ruff clean.
- Frontend: types, lint, unit tests (coverage 95%) and build OK. E2E 36/36 on desktop, Android size
  and iPhone size.
- The public form was run on this computer with the real fund prices and looked at on both sizes.

### Known limits
- One API process: enough for a first version, not for several servers.
- Never tried on a real server with a real domain, nor on a real iPhone.

### Decisions for the owner
1. A server and a domain name (the only costs).
2. Written permission for the exchange prices, or leave them hidden.
3. No AI, a local model, or a paid company.
4. A name and a contact address for the privacy page.
5. Ask a lawyer about the INPDP and the CMF's rules.
