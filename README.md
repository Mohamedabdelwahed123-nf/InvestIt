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
The agent graph (part 1) asks the missing questions one at a time (French or English), then calls
the calculator MCP server and prints both plans with their past bad / average / good outcomes.
The debate and the moderator's explanation come next.

```bash
make chat                                   # SAMPLE data; calculator started as a stdio subprocess
uv run python -m backend.agents.cli         # Postgres from DATABASE_URL
```

With `LLM_PROVIDER=fake` (default) no API key is needed: a small offline keyword reader replaces
the LLM (it understands simple answers like "1000 TND", "2 ans", "oui", "a bit worried"). Set
`LLM_PROVIDER`, `LLM_MODEL`, `LLM_MODEL_CHEAP` and `LLM_API_KEY` in `.env` and install the matching
`langchain-<provider>` package to use a real model.

## Layout
```
backend/   calculator/ (no AI) · agents/ (LangGraph) · safety/ · api/ (FastAPI) · data/ · db/ · tests/
frontend/  Next.js (later)
```

License: see `LICENSE`.
