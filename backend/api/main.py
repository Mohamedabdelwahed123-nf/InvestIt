"""Invesit HTTP API (FastAPI).

Run: uv run uvicorn backend.api.main:app --reload   (then open http://localhost:8000/docs)
Demo without Docker or an API key: CHECKPOINTER=memory API_DATA=sample LLM_PROVIDER=fake.

Routes: POST /chat (SSE), GET /funds, GET /funds/{fund_id}/stats, GET /health,
GET /market, GET /market/news, POST /market/votes, POST /market/suggestions (everyday prices).
GET /bourse, GET /bourse/news, GET /bourse/stocks/{ticker}, POST /bourse/portfolio,
POST /bourse/alerts (Tunis stock exchange, pretend portfolio), GET /bourse/index,
POST /bourse/past (ten years of the index, an amount replayed on past periods).
"""

import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import FastAPI, HTTPException, Path, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from backend.api import bourse, errors, market
from backend.api.bodylimit import BodySizeLimitMiddleware
from backend.api.chat import stream_turn
from backend.api.ratelimit import RateLimitMiddleware, SlidingWindowLimiter
from backend.api.resources import ApiResources, production_resources
from backend.api.schemas import ChatRequest, Envelope, Health, ok
from backend.calculator.schemas import DISCLAIMER, FundOut, FundStatsRequest, FundStatsResult
from backend.calculator.service import CalculatorError
from backend.config import Settings, get_settings
from backend.db.domain import Category

DESCRIPTION = f"""
Educational assistant for Tunisian savers: **the AI talks, the calculator counts**.

**Demo in this page** (Try it out on `POST /chat`, same `session_id` every time):
1. `{{"session_id": "demo-session-1", "message": "I have 1000 TND"}}` → a `question` event.
2. Answer each question (e.g. `12 months`, `yes`, `a bit worried`) until the `answer` event.

The answer quotes only calculator outputs and always ends with: *{DISCLAIMER}*
Fund data may be SAMPLE (synthetic) data: check `data_sources`.
"""

SSE_DOC = {
    200: {
        "description": "Server-Sent Events: `progress`*, then one `question`, `answer` or `error`.",
        "content": {
            "text/event-stream": {
                "example": 'event: progress\ndata: {"success": true, "data": {"node": "intake", '
                '"step": "Reading your answers"}, "error": null}\n\nevent: question\n'
                'data: {"success": true, "data": {"field": "months", "question": "How long '
                '...?", "language": "en"}, "error": null}\n\n'
            }
        },
    }
}


# A turn normally ends in seconds; a lock older than this is stale (client gone before the
# stream started, so the release below never ran) and is ignored.
BUSY_TIMEOUT_SECONDS = 300.0


def _resources(request: Request) -> ApiResources:
    return request.app.state.resources


def _lifespan(settings: Settings, resources: ApiResources | None):
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.busy_sessions = {}  # session_id -> time.monotonic() when the turn started
        if resources is not None:
            app.state.resources = resources
            yield
            return
        async with production_resources(settings) as built:
            app.state.resources = built
            yield

    return lifespan


async def _release(app: FastAPI, session_id: str, stream: AsyncIterator[str]):
    try:
        async for event in stream:
            yield event
    finally:
        app.state.busy_sessions.pop(session_id, None)


def _add_routes(app: FastAPI) -> None:
    @app.post("/chat", tags=["chat"], response_class=StreamingResponse, responses=SSE_DOC)
    async def chat(body: ChatRequest, request: Request) -> StreamingResponse:
        """Send one message; the reply streams as SSE. Memory is kept per `session_id`."""
        busy: dict[str, float] = request.app.state.busy_sessions
        now = time.monotonic()
        if now - busy.get(body.session_id, -BUSY_TIMEOUT_SECONDS) < BUSY_TIMEOUT_SECONDS:
            raise HTTPException(409, "This conversation is still answering. Wait for it.")
        busy[body.session_id] = now
        res = _resources(request)
        stream = stream_turn(res.graph, body.session_id, body.message, res.market)
        return StreamingResponse(
            _release(request.app, body.session_id, stream),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    @app.get("/funds", tags=["funds"])
    def list_funds(
        request: Request, category: Annotated[Category | None, Query()] = None
    ) -> Envelope[list[FundOut]]:
        """Funds known to the calculator (check `data_sources` in stats: may be SAMPLE)."""
        return ok(_resources(request).calculator.list_funds(category))

    @app.get("/funds/{fund_id}/stats", tags=["funds"])
    def fund_stats(
        request: Request, fund_id: Annotated[int, Path(ge=1, le=2_147_483_647)]
    ) -> Envelope[FundStatsResult]:
        """Past returns, volatility, max drawdown and worst 12 months of one fund."""
        calculator = _resources(request).calculator
        if not calculator.fund_exists(fund_id):
            raise HTTPException(404, f"No fund with id {fund_id}.")
        try:
            return ok(calculator.fund_stats(FundStatsRequest(fund_id=fund_id)))
        except CalculatorError as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.get("/health", tags=["health"])
    def health(request: Request) -> Envelope[Health]:
        res = _resources(request)
        return ok(Health(checkpointer=res.checkpointer, data=res.data))


def create_app(settings: Settings | None = None, resources: ApiResources | None = None) -> FastAPI:
    """Build the app. Without `resources`, real ones are built at startup from `settings`."""
    settings = settings or get_settings()
    app = FastAPI(
        title="Invesit API",
        version="0.1.0",
        description=DESCRIPTION,
        lifespan=_lifespan(settings, resources),
    )
    errors.install(app)
    app.add_middleware(BodySizeLimitMiddleware)
    app.add_middleware(
        RateLimitMiddleware, limiter=SlidingWindowLimiter(settings.rate_limit_per_minute)
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )
    _add_routes(app)
    app.include_router(market.router)
    app.include_router(bourse.router)
    return app


app = create_app()  # uvicorn backend.api.main:app (resources are built at startup)
