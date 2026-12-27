"""Calculator service: the adapter between the pure core, the fund repository and the tools.

The repository is injected (SQL in production, in-memory fake or SAMPLE data in tests). Every
known failure becomes a `CalculatorError` with a short, user-safe message.
"""

from collections.abc import Iterable
from pathlib import Path

from backend.calculator.core.money import MoneyError
from backend.calculator.core.plans import Plan, PlanError, Profile, make_plan
from backend.calculator.core.simulate import (
    Simulation,
    SimulationError,
    equal_weight_index,
    simulate,
)
from backend.calculator.core.stats import (
    FundStats,
    PricePoint,
    StatsError,
    category_stats,
    fund_stats,
)
from backend.calculator.schemas import (
    AllocationOut,
    CategoryStatsOut,
    FundOut,
    FundStatsOut,
    FundStatsRequest,
    FundStatsResult,
    MakePlanRequest,
    MakePlanResult,
    NavHistoryRequest,
    NavHistoryResult,
    NavPointOut,
    OutcomeOut,
    PlanOut,
    SimulateRequest,
    SimulateResult,
    SimulationOut,
)
from backend.db.domain import Category, Fund, NavPoint
from backend.db.repository import FundRepository, InMemoryFundRepository

SIMULATION_METHOD = (
    "bad / average / good = 10th / 50th / 90th percentile of what the plan would have become "
    "over every past rolling window of the same length; each category is an equal-weight index "
    "of its funds; no fees, no rebalancing, no randomness."
)


class CalculatorError(ValueError):
    """A known, user-safe calculator failure (message can be shown as-is)."""


def _load_csv_repository(directory: Path) -> InMemoryFundRepository:
    from backend.data.load_csv import load

    repo = InMemoryFundRepository()
    load(repo, directory / "funds.csv", directory / "nav_prices.csv")
    return repo


def load_sample_repository() -> InMemoryFundRepository:
    """In-memory repository filled with the SAMPLE CSVs (synthetic data, no database)."""
    from backend.data.load_csv import SAMPLE_DIR

    return _load_csv_repository(SAMPLE_DIR)


def load_cmf_repository() -> InMemoryFundRepository:
    """In-memory repository filled with the real CMF prices (`backend.data.cmf_vl`)."""
    from backend.data.cmf_vl import REAL_DIR

    return _load_csv_repository(REAL_DIR)


def _sources(points: Iterable[NavPoint]) -> list[str]:
    return sorted({p.source for p in points})


def _fund_out(fund: Fund) -> FundOut:
    return FundOut(
        id=fund.id,
        code=fund.code,
        name=fund.name,
        manager=fund.manager,
        category=fund.category,
        currency=fund.currency,
    )


def _plan_out(plan: Plan) -> PlanOut:
    return PlanOut(
        profile=plan.profile,
        amount_tnd=plan.amount,
        months=plan.months,
        risk_tolerance=plan.risk_tolerance,
        has_emergency_fund=plan.has_emergency_fund,
        national_bond_open=plan.national_bond_open,
        allocations=[
            AllocationOut(
                category=a.category, purpose=a.purpose, percent=a.percent, amount_tnd=a.amount
            )
            for a in plan.allocations
        ],
        equity_exposure_percent=plan.equity_exposure_percent,
        notes=list(plan.notes),
    )


def _simulation_out(plan: Plan, sim: Simulation) -> SimulationOut:
    return SimulationOut(
        profile=sim.profile,
        plan=_plan_out(plan),
        months=sim.months,
        window_count=sim.window_count,
        first_window_end=sim.first_window_end,
        last_window_end=sim.last_window_end,
        outcomes=[
            OutcomeOut(
                label=o.label,  # type: ignore[arg-type]
                percentile=o.percentile,
                final_value_tnd=o.final_value,
                gain_tnd=o.gain,
                return_rate=o.return_rate,
            )
            for o in sim.outcomes
        ],
    )


def _stats_out(fund: Fund, stats: FundStats) -> FundStatsOut:
    return FundStatsOut(
        fund=_fund_out(fund),
        start=stats.start,
        end=stats.end,
        observations=stats.observations,
        total_return=stats.total_return,
        annualised_return=stats.annualised_return,
        annualised_volatility=stats.annualised_volatility,
        max_drawdown=stats.max_drawdown,
        worst_12m_return=stats.worst_12m_return,
        gap_count=stats.gap_count,
        largest_gap_days=stats.largest_gap_days,
    )


def _category_out(funds: list[Fund], stats: list[FundStats]) -> CategoryStatsOut:
    core = category_stats(stats)
    return CategoryStatsOut(
        category=Category(core.category),
        fund_count=core.fund_count,
        start=core.start,
        end=core.end,
        mean_annualised_return=core.mean_annualised_return,
        mean_annualised_volatility=core.mean_annualised_volatility,
        worst_max_drawdown=core.worst_max_drawdown,
        worst_12m_return=core.worst_12m_return,
        funds=[_stats_out(f, s) for f, s in zip(funds, stats, strict=True)],
    )


class CalculatorService:
    """The four calculator operations, on top of an injected `FundRepository`."""

    def __init__(self, repository: FundRepository) -> None:
        self._repo = repository

    def _plans(self, req: MakePlanRequest) -> list[Plan]:
        profiles = [req.profile] if req.profile else list(Profile)
        try:
            return [
                make_plan(
                    req.amount,
                    req.months,
                    req.risk_tolerance,
                    req.has_emergency_fund,
                    profile,
                    national_bond_open=req.national_bond_open,
                )
                for profile in profiles
            ]
        except (PlanError, MoneyError) as exc:
            raise CalculatorError(str(exc)) from exc

    def list_funds(self, category: Category | None = None) -> list[FundOut]:
        """Every fund (optionally of one category), sorted by code."""
        funds = self._repo.get_category_funds(category) if category else self._repo.list_funds()
        return [_fund_out(f) for f in sorted(funds, key=lambda f: f.code)]

    def fund_exists(self, fund_id: int) -> bool:
        return self._repo.get_fund(fund_id) is not None

    def make_plan(self, req: MakePlanRequest) -> MakePlanResult:
        return MakePlanResult(plans=[_plan_out(p) for p in self._plans(req)])

    def _fund(self, fund_id: int) -> Fund:
        fund = self._repo.get_fund(fund_id)
        if fund is None:
            raise CalculatorError(f"no fund with id {fund_id}")
        return fund

    def _category_funds(self, category: Category) -> list[Fund]:
        funds = self._repo.get_category_funds(category)
        if not funds:
            raise CalculatorError(f"no funds in category: {category.value}")
        return funds

    def _category_history(
        self, categories: set[str], sources: set[str]
    ) -> dict[str, tuple[PricePoint, ...]]:
        history = {}
        for category in sorted(categories):
            navs = [
                self._repo.get_nav_history(f.id) for f in self._category_funds(Category(category))
            ]
            sources.update(_sources(p for series in navs for p in series))
            history[category] = equal_weight_index(navs)
        return history

    def simulate(self, req: SimulateRequest) -> SimulateResult:
        plans = self._plans(req)
        sources: set[str] = set()
        needed = {a.category.value for p in plans for a in p.allocations}
        try:
            history = self._category_history(needed, sources)
            sims = [_simulation_out(p, simulate(p, req.months, history)) for p in plans]
        except SimulationError as exc:
            raise CalculatorError(str(exc)) from exc
        return SimulateResult(
            simulations=sims, method=SIMULATION_METHOD, data_sources=sorted(sources)
        )

    def _core_stats(self, fund: Fund, sources: set[str]) -> FundStats:
        points = self._repo.get_nav_history(fund.id)
        sources.update(_sources(points))
        try:
            return fund_stats(fund.code, fund.category.value, points)
        except StatsError as exc:
            raise CalculatorError(f"fund {fund.code}: {exc}") from exc

    def fund_stats(self, req: FundStatsRequest) -> FundStatsResult:
        sources: set[str] = set()
        if req.fund_id is not None:
            fund = self._fund(req.fund_id)
            out = _stats_out(fund, self._core_stats(fund, sources))
            return FundStatsResult(fund=out, data_sources=sorted(sources))
        assert req.category is not None  # noqa: S101 - guaranteed by FundStatsRequest
        funds = self._category_funds(req.category)
        stats = [self._core_stats(f, sources) for f in funds]
        return FundStatsResult(category=_category_out(funds, stats), data_sources=sorted(sources))

    def get_nav_history(self, req: NavHistoryRequest) -> NavHistoryResult:
        fund = self._fund(req.fund_id)
        points = self._repo.get_nav_history(fund.id, req.start, req.end)
        return NavHistoryResult(
            fund=_fund_out(fund),
            count=len(points),
            points=[NavPointOut(date=p.date, nav=p.nav) for p in points],
            data_sources=_sources(points),
        )
