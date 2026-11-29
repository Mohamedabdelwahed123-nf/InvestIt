"""Pydantic schemas at the calculator boundary (MCP tools today, the HTTP API later).

Inputs are validated strictly (no unknown fields, no bool-as-int, bounded amounts and horizons).
Outputs carry Decimal values, which pydantic serialises to JSON as strings, so no float ever
appears on the wire.
"""

from datetime import date
from decimal import Decimal
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StrictBool, model_validator

from backend.calculator.core.plans import AssetCategory, Profile, Purpose, RiskTolerance
from backend.db.domain import Category

MAX_AMOUNT_TND = Decimal(10_000_000)
MAX_MONTHS = 360
DISCLAIMER = (
    "Estimate based on past data, not advice. Past results do not predict future results; "
    "you can lose money. Invesit never handles your money."
)

AmountTND = Annotated[
    Decimal,
    Field(
        gt=0,
        le=MAX_AMOUNT_TND,
        decimal_places=3,
        allow_inf_nan=False,
        description=f"Amount in TND, > 0 and <= {MAX_AMOUNT_TND}, at most 3 decimals. "
        "Send it as a string, e.g. '1000' or '1250.500'.",
    ),
]
Months = Annotated[
    int,
    Field(strict=True, ge=1, le=MAX_MONTHS, description=f"Horizon in months (1-{MAX_MONTHS})."),
]
FundId = Annotated[int, Field(strict=True, ge=1, description="Fund id (from fund_stats).")]


class _Input(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class PlanInputs(_Input):
    amount: AmountTND
    months: Months
    risk_tolerance: RiskTolerance = Field(
        description="How a 10% drop feels: low = very worried, medium = a bit, high = not much."
    )
    has_emergency_fund: StrictBool = Field(description="Does the saver already have one?")
    national_bond_open: StrictBool = Field(
        default=False, description="Is a national bond loan tranche open right now?"
    )


class MakePlanRequest(PlanInputs):
    profile: Profile | None = Field(default=None, description="Omit to get both profiles.")


class SimulateRequest(MakePlanRequest):
    pass


class FundStatsRequest(_Input):
    fund_id: FundId | None = None
    category: Category | None = None

    @model_validator(mode="after")
    def _exactly_one(self) -> Self:
        if (self.fund_id is None) == (self.category is None):
            raise ValueError("give exactly one of fund_id or category")
        return self


class NavHistoryRequest(_Input):
    fund_id: FundId
    start: date | None = None
    end: date | None = None

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if self.start and self.end and self.start > self.end:
            raise ValueError("start must be on or before end")
        return self


class _Output(BaseModel):
    model_config = ConfigDict(frozen=True)


class AllocationOut(_Output):
    category: AssetCategory
    purpose: Purpose
    percent: Decimal = Field(description="Percent of the whole amount.")
    amount_tnd: Decimal


class PlanOut(_Output):
    profile: Profile
    amount_tnd: Decimal
    months: int
    risk_tolerance: RiskTolerance
    has_emergency_fund: bool
    national_bond_open: bool
    allocations: list[AllocationOut]
    equity_exposure_percent: Decimal
    notes: list[str]


class MakePlanResult(_Output):
    plans: list[PlanOut]
    disclaimer: str = DISCLAIMER


class OutcomeOut(_Output):
    label: Literal["bad", "average", "good"]
    percentile: int
    final_value_tnd: Decimal
    gain_tnd: Decimal
    return_rate: Decimal = Field(description="Fraction (0.05 = 5%) over the whole horizon.")


class SimulationOut(_Output):
    profile: Profile
    plan: PlanOut
    months: int
    window_count: int
    first_window_end: date
    last_window_end: date
    outcomes: list[OutcomeOut]


class SimulateResult(_Output):
    simulations: list[SimulationOut]
    method: str
    data_sources: list[str]
    disclaimer: str = DISCLAIMER


class FundOut(_Output):
    id: int
    code: str
    name: str
    manager: str
    category: Category
    currency: str


class FundStatsOut(_Output):
    fund: FundOut
    start: date
    end: date
    observations: int
    total_return: Decimal
    annualised_return: Decimal
    annualised_volatility: Decimal
    max_drawdown: Decimal
    worst_12m_return: Decimal | None
    gap_count: int
    largest_gap_days: int


class CategoryStatsOut(_Output):
    category: Category
    fund_count: int
    start: date
    end: date
    mean_annualised_return: Decimal
    mean_annualised_volatility: Decimal
    worst_max_drawdown: Decimal
    worst_12m_return: Decimal | None
    funds: list[FundStatsOut]


class FundStatsResult(_Output):
    fund: FundStatsOut | None = None
    category: CategoryStatsOut | None = None
    conventions: str = "Rates are fractions (0.1 = 10%); see docs/PLAN.md 'Calculator statistics'."
    data_sources: list[str]
    disclaimer: str = DISCLAIMER


class NavPointOut(_Output):
    date: date
    nav: Decimal


class NavHistoryResult(_Output):
    fund: FundOut
    count: int
    points: list[NavPointOut]
    data_sources: list[str]
