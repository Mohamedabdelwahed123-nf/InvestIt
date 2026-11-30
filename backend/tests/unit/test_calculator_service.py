"""Tests for calculator/service.py — the repository adapter behind the MCP tools."""

from datetime import date
from decimal import Decimal

import pytest

from backend.calculator.schemas import (
    DISCLAIMER,
    FundStatsRequest,
    MakePlanRequest,
    NavHistoryRequest,
    SimulateRequest,
)
from backend.calculator.service import CalculatorError, CalculatorService
from backend.db.domain import Category, FundRecord, NavRecord
from backend.db.repository import InMemoryFundRepository

D = Decimal
SCENARIO = {"amount": "1000", "months": 12, "risk_tolerance": "medium", "has_emergency_fund": True}


@pytest.fixture(scope="module")
def service(sample_repo) -> CalculatorService:
    return CalculatorService(sample_repo)


def amounts(plan) -> dict[str, Decimal]:
    return {a.category: a.amount_tnd for a in plan.allocations}


def test_make_plan_returns_both_profiles(service: CalculatorService) -> None:
    result = service.make_plan(MakePlanRequest.model_validate(SCENARIO))
    cautious, growth = result.plans
    assert (cautious.profile, growth.profile) == ("cautious", "growth")
    assert amounts(cautious) == {"bond_sicav": D("800.000"), "mixed_sicav": D("200.000")}
    assert amounts(growth) == {
        "bond_sicav": D("500.000"),
        "mixed_sicav": D("400.000"),
        "equity_sicav": D("100.000"),
    }
    assert sum(a.amount_tnd for a in cautious.allocations) == D("1000")
    assert result.disclaimer == DISCLAIMER


def test_make_plan_single_profile(service: CalculatorService) -> None:
    result = service.make_plan(MakePlanRequest.model_validate({**SCENARIO, "profile": "growth"}))
    assert [p.profile for p in result.plans] == ["growth"]


def test_simulate_on_sample_data(service: CalculatorService) -> None:
    result = service.simulate(SimulateRequest.model_validate(SCENARIO))
    assert [s.profile for s in result.simulations] == ["cautious", "growth"]
    for sim in result.simulations:
        bad, average, good = sim.outcomes
        assert (bad.label, average.label, good.label) == ("bad", "average", "good")
        assert bad.final_value_tnd <= average.final_value_tnd <= good.final_value_tnd
        assert sim.window_count >= 20
        assert sim.plan.amount_tnd == D("1000")
    assert result.data_sources == ["SAMPLE"]
    assert result.disclaimer == DISCLAIMER


def test_simulate_is_deterministic(service: CalculatorService) -> None:
    req = SimulateRequest.model_validate(SCENARIO)
    assert service.simulate(req) == service.simulate(req)


def test_simulate_too_long_horizon_gives_clear_error(service: CalculatorService) -> None:
    req = SimulateRequest.model_validate({**SCENARIO, "months": 60})
    with pytest.raises(CalculatorError, match="history is too short"):
        service.simulate(req)


def test_simulate_category_without_funds() -> None:
    repo = InMemoryFundRepository()
    repo.upsert_funds([FundRecord("B", "SAMPLE B", "M", Category.BOND_SICAV)])
    repo.upsert_nav_prices(
        NavRecord("B", date(2024, 1, d), D(100 + d), "SAMPLE") for d in range(1, 29)
    )
    req = SimulateRequest.model_validate({**SCENARIO, "profile": "growth"})
    with pytest.raises(CalculatorError, match="no funds in category: equity_sicav"):
        CalculatorService(repo).simulate(req)


def test_fund_stats_for_one_fund(service: CalculatorService, sample_repo) -> None:
    fund = sample_repo.list_funds()[0]
    result = service.fund_stats(FundStatsRequest(fund_id=fund.id))
    assert result.fund is not None and result.category is None
    assert result.fund.fund.code == fund.code
    assert result.fund.observations > 20
    assert result.fund.max_drawdown <= 0
    assert result.data_sources == ["SAMPLE"]


def test_fund_stats_for_a_category(service: CalculatorService) -> None:
    result = service.fund_stats(FundStatsRequest.model_validate({"category": "mixed_sicav"}))
    assert result.category is not None and result.fund is None
    assert result.category.fund_count == 2
    assert [f.fund.code for f in result.category.funds] == ["SMP-MIX-1", "SMP-MIX-2"]


def test_fund_stats_unknown_fund(service: CalculatorService) -> None:
    with pytest.raises(CalculatorError, match="no fund with id 999"):
        service.fund_stats(FundStatsRequest(fund_id=999))


def test_fund_stats_empty_category() -> None:
    req = FundStatsRequest.model_validate({"category": "equity_fcp"})
    with pytest.raises(CalculatorError, match="no funds in category: equity_fcp"):
        CalculatorService(InMemoryFundRepository()).fund_stats(req)


def test_fund_stats_too_short_history() -> None:
    repo = InMemoryFundRepository()
    repo.upsert_funds([FundRecord("B", "SAMPLE B", "M", Category.BOND_SICAV)])
    repo.upsert_nav_prices(NavRecord("B", date(2024, 1, d), D(100), "SAMPLE") for d in (1, 2))
    with pytest.raises(CalculatorError, match="at least 20"):
        CalculatorService(repo).fund_stats(FundStatsRequest(fund_id=1))


def test_nav_history_with_range(service: CalculatorService, sample_repo) -> None:
    fund = sample_repo.list_funds()[0]
    req = NavHistoryRequest.model_validate(
        {"fund_id": fund.id, "start": "2024-01-01", "end": "2024-01-31"}
    )
    result = service.get_nav_history(req)
    assert result.fund.id == fund.id
    assert result.count == len(result.points) > 0
    assert all(date(2024, 1, 1) <= p.date <= date(2024, 1, 31) for p in result.points)
    assert all(isinstance(p.nav, Decimal) for p in result.points)
    assert result.data_sources == ["SAMPLE"]


def test_nav_history_unknown_fund(service: CalculatorService) -> None:
    with pytest.raises(CalculatorError, match="no fund with id 42"):
        service.get_nav_history(NavHistoryRequest(fund_id=42))


def test_decimals_serialise_as_strings(service: CalculatorService) -> None:
    dumped = service.make_plan(MakePlanRequest.model_validate(SCENARIO)).model_dump(mode="json")
    line = dumped["plans"][0]["allocations"][0]
    assert line["amount_tnd"] == "800.000"
    assert isinstance(line["percent"], str)


def test_core_errors_become_calculator_errors(service: CalculatorService) -> None:
    unchecked = MakePlanRequest.model_construct(
        amount=D("-1"),
        months=12,
        risk_tolerance="medium",
        has_emergency_fund=True,
        national_bond_open=False,
        profile=None,
    )
    with pytest.raises(CalculatorError, match="negative"):
        service.make_plan(unchecked)
