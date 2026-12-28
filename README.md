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
make up                     # Postgres 16 + pgvector and Langfuse (http://localhost:3001)
```

### One command, free / Une seule commande, gratuit
```bash
ollama pull qwen3:4b-instruct   # once: a free local model (https://ollama.com), ~2.5 GB
uv run python -m backend.dev   # or: make dev  -> http://localhost:3000
```
Starts the API (port 8000) and the website (port 3000) with no Docker and no API key:
conversations stay in memory and answers come from the local model (`qwen3:4b-instruct`, else
`qwen3:8b`; not the plain `qwen3:4b`, which thinks out loud and is very slow). Without Ollama the offline keyword reader answers instead. Anything you set in
`.env` wins over these defaults.

Lance l'API et le site sans Docker ni clé : le modèle local répond (Ollama), sinon le lecteur
hors ligne. Ce qui est dans `.env` est toujours prioritaire.

Status: backend complete (Days 1–10); website (Day 11); free local AI through Ollama (Day 12);
real CMF fund prices and everyday prices (Day 13); Tunis exchange (Day 14); Investir page for
phones, with ten years of the Tunindex (Day 15); ready to be put online (Day 16).

## Put it online / Mettre en ligne
One small server, free software, HTTPS included: follow [docs/DEPLOY.md](docs/DEPLOY.md).
The exchange prices stay hidden there until their owner allows them.

Un seul petit serveur, logiciels gratuits, HTTPS compris : suivez le guide. Les prix de la Bourse y
restent cachés jusqu'à l'autorisation de leur propriétaire.

## Website / Site web
FR — Un chat en français (anglais en un clic) : il pose les questions, puis affiche les deux plans,
le graphique mauvais / moyen / bon scénario, les sources citées et, toujours en dernier,
l'avertissement. Le site ne calcule aucun chiffre : il met seulement en forme ceux du calculateur.

EN — A chat in French (English one click away): it asks the questions, then shows both plans, the
bad / average / good chart, the cited sources and, always last, the disclaimer. The website never
computes a number; it only formats the calculator's.

FR — La page « Investir » montre aussi, à part, le même montant dans le Tunindex (pire période
comprise), d'où viennent les gains et les pertes, un simulateur de versement mensuel et les étapes
pour commencer, avec leurs sources officielles. La ligne en fond de page est le vrai Tunindex.

EN — The "Invest" page also shows, apart, the same amount in the Tunindex (worst period included),
where gains and losses come from, a monthly saving simulator and the steps to really start, with
their official sources. The line behind the page is the real Tunindex.

```bash
make api-demo            # terminal 1: backend on :8000, no Docker, no API key
make web                 # terminal 2: http://localhost:3000
make web-test            # lint, types, unit/component tests with coverage
make web-e2e             # all pages in Chromium (desktop, Android size) and WebKit (iPhone size)
                         # first time: cd frontend && npx playwright install chromium webkit
make web-demo            # records a demo video: frontend/demo-output/invesit-demo.webm
```
Details: `frontend/README.md`.

## Everyday prices / Prix du quotidien
FR — La page `/prix` montre ce qui monte, baisse ou manque : prix publiés, actualités et votes des
lecteurs, pour 70 produits classés par rayon. Le chat répond aussi à ces questions, sans IA.

EN — The `/prix` page shows what is rising, falling or missing: published prices, news and readers'
votes, for 70 products by aisle. The chat answers these questions too, without any AI.

```bash
make market                       # prices + news (make dev also does it at each start)
make market ARGS=--news-only      # news only
make market ARGS=--suggestions    # products suggested by readers, to review by hand
```
- **Prices:** monthly wholesale reports of the Bir El Kassaa market (ONAGRI, published some months
  late: the month is always shown) and official fuel and gas prices
  (`backend/market/official_prices.csv`, updated by hand). Other products say "no verified price".
- **News:** the Ministry of Commerce, five radios (Mosaïque FM, Express FM, RTCI, Jawhara FM,
  Diwan FM) and seven news sites, through their public feeds (Diwan FM has none: its news pages).
  Only the headline, date, source and link are kept.
- **Seasons:** shown when a price moved the same way in every past year observed (3 at least).
  This describes the past; it is not a forecast.
- **Votes:** anonymous, one live vote per browser and product, counted for 30 days. They are
  opinions and can be gamed. To add a product, add a line to `backend/market/catalog.csv`.

## Bourse / Stock exchange

FR — La page `/bourse` sert à apprendre : cours de clôture des actions tunisiennes, Tunindex,
portefeuille fictif de 10 000 dinars, comparaison avec les fonds obligataires, alertes et leçons.
Aucun ordre réel, aucun signal d'achat ou de vente, aucune prévision.

EN — The `/bourse` page is for learning: closing prices of Tunisian shares, the Tunindex, a pretend
portfolio of 10,000 dinars, a comparison with bond funds, price alerts and lessons. No real order,
no buy or sell signal, no forecast.

```bash
make bourse    # prices + company news; about 20 minutes the first time (make dev also does it)
```

- **Prices:** daily files of [IlBoursa](https://www.ilboursa.com), one request every 3 seconds, kept
  in `backend/data/bourse.db` (never committed). **The site's content is under copyright: before
  putting these prices online, ask IlBoursa or the exchange for permission.**
- **Orders:** executed at the last known closing price, with 1% of fees per order. This rate is an
  assumption: the broker's part is negotiable. Dividends are not counted.
- **Ten years of the Tunindex:** downloaded once, a few minutes. The index counts dividends but no
  fees. Results come from overlapping past periods: the page says how many follow one another.
- **Checks:** a price far from both the day before and the day after is left out as a misprint; a
  share not traded for 30 days cannot be ordered.
- **Private:** orders and alerts stay in the visitor's browser. Alerts are checked when the page is
  opened; no message is sent.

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

Connect an MCP client (MCP Inspector, LangChain `langchain-mcp-adapters`...) with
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
Free and local (default of `make dev`): `LLM_PROVIDER=ollama`, `LLM_MODEL=qwen3:4b-instruct` (or `qwen3:8b`), no key.
Thinking is off (`LLM_REASONING=false`) because it is much faster and keeps structured output
clean; `OLLAMA_BASE_URL`, `LLM_NUM_CTX` and `LLM_TIMEOUT_SECONDS` tune the local server.

1. Cloud providers need their package (only one), e.g. `uv add langchain-anthropic`
   (or `langchain-openai`, `langchain-mistralai`, `langchain-google-genai`); `langchain-ollama`
   is already installed.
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
| `GET /market` | products by aisle: price, history, season, votes |
| `GET /market/news?direction=&product=` | headlines of the last 60 days |
| `POST /market/votes`, `POST /market/suggestions` | one vote (up, down, same, missing); a missing product |
| `GET /bourse`, `GET /bourse/stocks/{ticker}` | last session, every share; one share with its year |
| `GET /bourse/index` | the index over ten years, thinned to be drawn |
| `POST /bourse/past` | an amount paid once or every month, replayed on the past periods |
| `GET /bourse/news?limit=` | company headlines of the last 90 days |
| `POST /bourse/portfolio`, `POST /bourse/alerts` | compute pretend orders; check price alerts (nothing is stored) |
| `GET /health` | status, checkpointer and data mode |

Every JSON body (and every SSE `data`) is `{success, data, error}`. Errors never contain stack
traces; validation errors name the field without echoing the input. Rate limit: N requests/min
per IP (in-process). CORS origins from `CORS_ORIGINS`. See `.env.example`.

## Real data and prospectuses / Données réelles et prospectus
```bash
make cmf                               # daily fund prices from the CMF site -> backend/data/real/
make parse-cmf ARGS=--dry-run          # CMF bulletin PDFs in backend/data/raw/ -> NAV rows
make crosscheck ARGS="a.csv b.csv"     # NAV gaps > 1% between two sources -> data_flags
make migrate && make ingest            # prospectus PDFs in backend/data/prospectuses/ -> pgvector
```
`make cmf` downloads three years of the CMF's daily sheets slowly, one by one (several hours the
first time, then only the new days). `make dev` uses these real prices as soon as they cover two
years (`API_DATA=cmf`); until then it uses the SAMPLE funds.

With `RAG_STORE=db` the moderator may look up definitions in the prospectuses and cites them as
`[document, p. N]`; the safety check only accepts citations of passages it really retrieved.
Expected bulletin format and the files to provide: `docs/CMF_FORMAT.md`.

## Safety and evals / Sécurité et évaluations
EN — Every draft goes through two layers before the saver sees it:
1. **Rules (no AI)**: every number must come from the calculator. A percentage presented as a
   return must be a calculator return. There must be no promise word, no verdict phrase, and only
   citations of passages that were really retrieved.
2. **LLM judge (optional, `SAFETY_JUDGE=true`)**: reads drafts that passed the rules and looks for
   advice, verdicts, promises and unsupported claims, even when they are paraphrased.

A refused draft is rewritten (at most 2 times). After that, or if the judge is down, a neutral
template written by code is shown. The disclaimer always comes last.

FR — Chaque brouillon passe deux contrôles avant d'être montré :
1. **Des règles (sans IA)** : chaque chiffre vient du calculateur. Un pourcentage présenté comme
   un rendement doit être un rendement du calculateur. Aucune promesse, aucun verdict, et
   seulement des citations de passages réellement trouvés.
2. **Un juge IA (optionnel, `SAFETY_JUDGE=true`)** : il relit les brouillons acceptés par les
   règles et repère conseils, verdicts, promesses et affirmations sans source, même reformulés.

Un brouillon refusé est réécrit (2 fois au plus). Ensuite, ou si le juge est indisponible, un
modèle neutre écrit par le code est affiché. L'avertissement est toujours à la fin.

```bash
make evals                  # 31 scenarios EN/FR, offline (scripted models), Markdown report
make evals-live ARGS=--judge  # the same conversations with the configured LLM provider
make evals ARGS=--upload    # also upload them as a Langfuse dataset
```
Latest results and metrics (invented numbers, promises, verdicts, questions): `docs/EVALS.md`.

## Layout
```
backend/   calculator/ (no AI) · agents/ (LangGraph) · safety/ (rules + LLM judge) · api/ (FastAPI)
           market/ (everyday prices, news, votes; no AI)
           bourse/ (Tunis exchange prices, pretend portfolio; no AI)
           data/ · rag/ · db/ · evals/ · tests/ (unit, integration, evals/scenarios/*.yaml)
frontend/  Next.js — chat streaming from /chat, the two plans, bad/average/good chart (fr/en)
```

License: see `LICENSE`.
