# Invesit

> **Estimation éducative, pas un conseil. / Educational estimate, not advice.**

## FR — C'est quoi ?
Invesit est un assistant éducatif pour les épargnants tunisiens. Vous dites « j'ai 1 000 TND »,
Invesit pose les questions manquantes (horizon, épargne de précaution, tolérance au risque),
puis un **calculateur sans IA** construit deux plans — *Prudent* et *Croissance* — avec des
simulations mauvais / moyen / bon scénario tirées de l'historique. Deux agents IA débattent de ces
plans, un modérateur explique le compromis, et un contrôle de sécurité filtre la réponse.
Invesit ne donne **jamais** de verdict, ne promet **aucun** rendement et ne manipule **jamais**
d'argent : vous investissez vous-même auprès d'un intermédiaire agréé par le CMF.

**Principe : « l'IA parle, le calculateur compte ».** Chaque chiffre affiché vient de Python pur
(`Decimal`, arrondi au millime). Les modèles de langage ne font qu'expliquer ces chiffres.

## EN — What is it?
Invesit is an educational assistant for Tunisian savers. You say "I have 1,000 TND", Invesit asks
the missing questions, a **no-AI calculator** builds two plans — *Cautious* and *Growth* — with
bad / average / good simulations from historical data. Two AI agents debate the plans, a moderator
explains the trade-off, and a safety check filters the answer. It never gives a verdict, never
promises returns, and never handles money.

**Principle: "the AI talks, the calculator counts."** Every number comes from plain Python with
`Decimal`; language models only explain tool outputs.

## Run it / Lancer le projet
Requirements: Python 3.12, [uv](https://docs.astral.sh/uv/), Docker (optional, for Postgres/Langfuse).

```bash
cp .env.example .env        # fill in passwords; never commit .env
make install                # uv sync
make lint                   # ruff check + format check
make test                   # pytest with coverage
make up                     # Postgres 16 + pgvector and Langfuse via Docker Compose
```

Status: backend under construction.
The frontend (Next.js) comes last.

## Calculator MCP server / Serveur MCP du calculateur
The calculator (no AI) is exposed as an [MCP](https://modelcontextprotocol.io) server with four
read-only tools: `make_plan`, `simulate`, `fund_stats`, `get_nav_history`. Amounts are TND strings
with 3 decimals (e.g. `"1000.000"`), rates are fractions (`0.05` = 5%), and every plan/simulation
result carries the disclaimer "estimate, not advice".

```bash
make mcp                                                   # stdio, SAMPLE data, no database
uv run python -m backend.calculator.mcp_server             # stdio, Postgres from DATABASE_URL
uv run python -m backend.calculator.mcp_server --sample --transport streamable-http
                                                           # HTTP on http://127.0.0.1:8000/mcp
```

Connect an MCP client (Claude Desktop, MCP Inspector, LangChain `langchain-mcp-adapters`...) with
a stdio entry such as:

```json
{
  "mcpServers": {
    "invesit-calculator": {
      "command": "uv",
      "args": ["run", "--directory", "/path/to/InvestIt",
               "python", "-m", "backend.calculator.mcp_server", "--sample"]
    }
  }
}
```

Or inspect it interactively: `npx @modelcontextprotocol/inspector uv run python -m
backend.calculator.mcp_server --sample`. Example call: `make_plan` with
`{"amount": "1000", "months": 12, "risk_tolerance": "medium", "has_emergency_fund": true}`.
`--sample` serves the synthetic SAMPLE funds (not real data).

## Terminal chat / Chat dans le terminal
The agent graph asks the missing questions one at a time (French or English), calls the calculator
MCP server, lets a *cautious* and a *growth* agent argue in parallel using only the tool outputs,
and prints the moderator's explanation once it passes the safety check (every number must come
from the calculator, no promise words, no verdict). After 2 refused rewrites a neutral template
written by code is shown instead. The disclaimer always ends the answer.

```bash
make chat                                   # SAMPLE data; calculator started as a stdio subprocess
uv run python -m backend.agents.cli         # Postgres from DATABASE_URL
```

With `LLM_PROVIDER=fake` (default) no API key is needed: a small offline keyword reader replaces
the LLM (it understands simple answers like "1000 TND", "2 ans", "oui", "a bit worried"); the plans
are printed but there is no real debate text.

### With a real model / Avec un vrai modèle
1. Install the provider package (only one is needed), e.g. `uv add langchain-anthropic`
   (or `langchain-openai`, `langchain-mistralai`, `langchain-google-genai`, `langchain-ollama`).
2. In `.env` (never commit it):
   ```bash
   LLM_PROVIDER=anthropic          # anthropic | openai | mistral | google | ollama
   LLM_MODEL=<strong model id>     # moderator + intake
   LLM_MODEL_CHEAP=<cheap model id> # the two debaters (falls back to LLM_MODEL)
   LLM_API_KEY=<your key>          # not needed for ollama
   ```
3. `make chat`. A missing key or package is reported as a configuration error, nothing runs.

Optional tracing: set `LANGFUSE_PUBLIC_KEY` / `LANGFUSE_SECRET_KEY` (and `LANGFUSE_HOST`) and
install the SDK (`uv add "langfuse<3"` for the v2 server in docker-compose, or `uv add langfuse`
for a v3 server). Every graph node and LLM call is then traced; without keys tracing is off.

## HTTP API / API HTTP
FastAPI on top of the same graph. `POST /chat` streams Server-Sent Events; the conversation is
remembered per `session_id` by the LangGraph Postgres checkpointer (tables created at startup).

```bash
make api-demo   # no Docker, no key: in-memory memory, SAMPLE data, offline reader
make api        # Postgres memory + DATABASE_URL data (run `make up migrate load-sample` first)
```

Open <http://localhost:8000/docs> (Swagger) and use *Try it out* on `POST /chat` with the same
`session_id` each time: `I have 1000 TND`, then `12 months`, `yes`, `a bit worried`.
With curl: `curl -N -X POST localhost:8000/chat -H 'Content-Type: application/json'
-d '{"session_id":"demo-session-1","message":"I have 1000 TND"}'`.

| Route | What |
|---|---|
| `POST /chat` `{session_id, message}` | SSE: `progress` (one per graph node), then `question` *or* `answer` *or* `error` |
| `GET /funds?category=` | funds known to the calculator |
| `GET /funds/{id}/stats` | returns, volatility, max drawdown, worst 12 months (Decimal as strings) |
| `GET /health` | status, checkpointer and data mode |

Every JSON body (and every SSE `data`) is `{success, data, error}`. Errors never contain stack
traces; validation errors name the field without echoing the input. Rate limit: N requests/min
per IP (in-process). CORS origins from `CORS_ORIGINS`. See `.env.example`.

## Real data and prospectuses / Données réelles et prospectus
```bash
make parse-cmf ARGS=--dry-run          # CMF bulletin PDFs in backend/data/raw/ -> NAV rows
make crosscheck ARGS="a.csv b.csv"     # NAV gaps > 1% between two sources -> data_flags
make migrate && make ingest            # prospectus PDFs in backend/data/prospectuses/ -> pgvector
```
With `RAG_STORE=db` the moderator may look up definitions in the prospectuses and cites them as
`[document, p. N]`; the safety check only accepts citations of passages it really retrieved.
Expected bulletin format and the files to provide: `docs/CMF_FORMAT.md`.

## Layout
```
backend/   calculator/ (no AI) · agents/ (LangGraph) · safety/ · api/ (FastAPI) · data/ · rag/ · db/ · tests/
frontend/  Next.js (later)
```

License: see `LICENSE`.
