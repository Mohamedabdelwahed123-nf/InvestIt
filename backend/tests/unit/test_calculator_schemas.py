"""Tests for calculator/schemas.py — input validation at the tool boundary."""

from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from backend.calculator.schemas import (
    MAX_AMOUNT_TND,
    MAX_MONTHS,
    FundStatsRequest,
    MakePlanRequest,
    NavHistoryRequest,
    SimulateRequest,
)

BASE = {"amount": "1000", "months": 12, "risk_tolerance": "medium", "has_emergency_fund": True}


def test_valid_plan_request_parses_amount_as_decimal() -> None:
    req = MakePlanRequest.model_validate(BASE)
    assert req.amount == Decimal("1000")
    assert isinstance(req.amount, Decimal)
    assert req.profile is None
    assert req.national_bond_open is False


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("amount", "0"),
        ("amount", "-5"),
        ("amount", str(MAX_AMOUNT_TND + 1)),
        ("amount", "10.0001"),
        ("amount", "abc"),
        ("amount", "NaN"),
        ("amount", "Infinity"),
        ("months", 0),
        ("months", MAX_MONTHS + 1),
        ("months", "12"),
        ("months", True),
        ("months", 12.5),
        ("risk_tolerance", "extreme"),
        ("has_emergency_fund", "yes"),
        ("has_emergency_fund", 1),
    ],
)
def test_invalid_plan_inputs_are_rejected(field: str, value: object) -> None:
    with pytest.raises(ValidationError):
        MakePlanRequest.model_validate({**BASE, field: value})


def test_unknown_fields_are_rejected() -> None:
    with pytest.raises(ValidationError):
        MakePlanRequest.model_validate({**BASE, "guarantee": True})


def test_amount_limits_are_inclusive() -> None:
    assert MakePlanRequest.model_validate({**BASE, "amount": "0.001"}).amount == Decimal("0.001")
    top = MakePlanRequest.model_validate({**BASE, "amount": str(MAX_AMOUNT_TND)})
    assert top.amount == MAX_AMOUNT_TND


def test_simulate_request_accepts_profile() -> None:
    assert SimulateRequest.model_validate({**BASE, "profile": "growth"}).profile == "growth"
    with pytest.raises(ValidationError):
        SimulateRequest.model_validate({**BASE, "profile": "aggressive"})


def test_fund_stats_request_needs_exactly_one_target() -> None:
    assert FundStatsRequest.model_validate({"fund_id": 3}).fund_id == 3
    assert FundStatsRequest.model_validate({"category": "bond_sicav"}).category == "bond_sicav"
    for bad in ({}, {"fund_id": 1, "category": "bond_sicav"}, {"fund_id": 0}, {"category": "x"}):
        with pytest.raises(ValidationError):
            FundStatsRequest.model_validate(bad)


def test_nav_history_request_checks_dates() -> None:
    req = NavHistoryRequest.model_validate(
        {"fund_id": 1, "start": "2024-01-01", "end": "2024-02-01"}
    )
    assert req.start == date(2024, 1, 1)
    with pytest.raises(ValidationError):
        NavHistoryRequest.model_validate({"fund_id": 1, "start": "2024-02-01", "end": "2024-01-01"})
    with pytest.raises(ValidationError):
        NavHistoryRequest.model_validate({"fund_id": -1})
