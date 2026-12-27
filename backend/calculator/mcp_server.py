"""Calculator MCP server (FastMCP): make_plan, simulate, fund_stats, get_nav_history. No AI.

The fund repository is injected into `build_server`, so tests pass a fake or SAMPLE repository
and production passes the Postgres one. Every tool validates its input with the pydantic schemas
in `backend.calculator.schemas`; known failures become short tool errors, unexpected ones are
logged and reported as a generic "internal error" (never a stack trace).

Run: uv run python -m backend.calculator.mcp_server [--sample | --cmf] [--transport ...]
"""

import argparse
import logging
import sys
from collections.abc import Callable, Sequence
from datetime import date
from typing import Annotated, Literal

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import BaseModel, Field, StrictBool, ValidationError

from backend.calculator.core.plans import Profile, RiskTolerance
from backend.calculator.schemas import (
    AmountTND,
    FundId,
    FundStatsRequest,
    FundStatsResult,
    MakePlanRequest,
    MakePlanResult,
    Months,
    NavHistoryRequest,
    NavHistoryResult,
    SimulateRequest,
    SimulateResult,
)
from backend.calculator.service import CalculatorError, CalculatorService
from backend.db.domain import Category
from backend.db.repository import FundRepository

logger = logging.getLogger(__name__)

SERVER_NAME = "invesit-calculator"
TOOL_NAMES = ("make_plan", "simulate", "fund_stats", "get_nav_history")
INSTRUCTIONS = (
    "Deterministic calculator for Tunisian savers (no AI). Every number you tell the user must "
    "come from these tool outputs. Amounts are TND strings with 3 decimals; rates are fractions. "
    "Always repeat the disclaimer: estimates, not advice."
)
_READ_ONLY = ToolAnnotations(readOnlyHint=True, idempotentHint=True, openWorldHint=False)

Tolerance = Annotated[
    RiskTolerance,
    Field(description="How a 10% drop feels: low = very worried, medium = a bit, high = not much."),
]
EmergencyFund = Annotated[StrictBool, Field(description="Does the saver already have one?")]
NationalBondOpen = Annotated[
    StrictBool, Field(description="Is a national bond loan tranche open right now?")
]
OptionalProfile = Annotated[Profile | None, Field(description="Omit to get both profiles.")]


def _describe(err: ValidationError) -> str:
    parts = []
    for e in err.errors():
        msg = e["msg"].removeprefix("Value error, ")
        field = ".".join(str(p) for p in e["loc"])
        parts.append(f"{field}: {msg}" if field else msg)
    return "invalid input: " + "; ".join(parts)


def _run[R: BaseModel](tool: str, model: type[BaseModel], args: dict, op: Callable) -> R:
    """Validate `args` with `model`, run `op`, turn every failure into a safe ToolError.

    `args` is the tool's `locals()`: only the model's own fields are kept.
    """
    fields = {k: v for k, v in args.items() if k in model.model_fields}
    try:
        return op(model.model_validate(fields))
    except ValidationError as exc:
        raise ToolError(_describe(exc)) from None
    except CalculatorError as exc:
        raise ToolError(str(exc)) from None
    except Exception:
        logger.exception("calculator tool %s failed", tool)
        raise ToolError(f"internal error in {tool}; nothing was computed") from None


def build_server(repository: FundRepository) -> FastMCP:
    """FastMCP server exposing the four calculator tools on top of `repository`."""
    service = CalculatorService(repository)
    mcp = FastMCP(SERVER_NAME, instructions=INSTRUCTIONS)

    @mcp.tool(annotations=_READ_ONLY)
    def make_plan(
        amount: AmountTND,
        months: Months,
        risk_tolerance: Tolerance,
        has_emergency_fund: EmergencyFund,
        national_bond_open: NationalBondOpen = False,
        profile: OptionalProfile = None,
    ) -> MakePlanResult:
        """Build the Cautious and Growth allocation plans (TND amounts per fund category)."""
        return _run("make_plan", MakePlanRequest, locals(), service.make_plan)

    @mcp.tool(annotations=_READ_ONLY)
    def simulate(
        amount: AmountTND,
        months: Months,
        risk_tolerance: Tolerance,
        has_emergency_fund: EmergencyFund,
        national_bond_open: NationalBondOpen = False,
        profile: OptionalProfile = None,
    ) -> SimulateResult:
        """Bad / average / good outcomes of each plan over past rolling windows of `months`."""
        return _run("simulate", SimulateRequest, locals(), service.simulate)

    @mcp.tool(annotations=_READ_ONLY)
    def fund_stats(
        fund_id: FundId | None = None, category: Category | None = None
    ) -> FundStatsResult:
        """Statistics (return, volatility, drawdown, worst 12 months) of one fund or a category.

        Give exactly one of `fund_id` or `category`; a category also lists its funds and ids.
        """
        return _run("fund_stats", FundStatsRequest, locals(), service.fund_stats)

    @mcp.tool(annotations=_READ_ONLY)
    def get_nav_history(
        fund_id: FundId, start: date | None = None, end: date | None = None
    ) -> NavHistoryResult:
        """NAV (price per share) history of one fund, optionally between two ISO dates."""
        return _run("get_nav_history", NavHistoryRequest, locals(), service.get_nav_history)

    return mcp


def _repository(sample: bool, db_url: str | None, *, cmf: bool = False) -> FundRepository:
    if cmf:
        from backend.calculator.service import load_cmf_repository

        return load_cmf_repository()
    if sample:
        from backend.calculator.service import load_sample_repository

        return load_sample_repository()
    from backend.db.repository import SqlFundRepository
    from backend.db.session import make_engine, make_session_factory

    return SqlFundRepository(make_session_factory(make_engine(db_url)))


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the Invesit calculator MCP server.")
    files = parser.add_mutually_exclusive_group()
    files.add_argument("--sample", action="store_true", help="serve the SAMPLE CSVs, no DB")
    files.add_argument("--cmf", action="store_true", help="serve the real CMF prices, no DB")
    parser.add_argument("--db-url", default=None, help="defaults to DATABASE_URL")
    parser.add_argument("--transport", choices=("stdio", "streamable-http"), default="stdio")
    parser.add_argument(
        "--log-level", choices=("DEBUG", "INFO", "WARNING", "ERROR"), default="INFO"
    )
    args = parser.parse_args(argv)
    logging.basicConfig(
        level=args.log_level, stream=sys.stderr, force=True
    )  # stdout is the MCP channel
    transport: Literal["stdio", "streamable-http"] = args.transport
    build_server(_repository(args.sample, args.db_url, cmf=args.cmf)).run(transport=transport)
    return 0


if __name__ == "__main__":
    sys.exit(main())
