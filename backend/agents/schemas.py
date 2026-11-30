"""Structured outputs the agents ask the LLM for.

The LLM only *transcribes* what the user said; it never computes. A horizon in years is
returned as value + unit and converted to months in code.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class IntakeExtraction(BaseModel):
    """What the saver has told us so far. Use null for anything not clearly stated."""

    model_config = ConfigDict(extra="ignore")

    language: Literal["fr", "en"] = Field(
        default="en", description="Language the user writes in: 'fr' (French) or 'en' (English)."
    )
    amount_tnd: str | None = Field(
        default=None,
        description="Amount to invest in TND, digits only with '.' as decimal separator, exactly "
        "as the user stated it (e.g. '1000', '1250.5'). Null if not stated. Never compute.",
    )
    horizon_value: str | None = Field(
        default=None,
        description="How long the money can stay invested, the number exactly as stated "
        "(e.g. '18', '2', '1.5'). Null if not stated.",
    )
    horizon_unit: Literal["months", "years"] | None = Field(
        default=None, description="Unit of horizon_value."
    )
    has_emergency_fund: bool | None = Field(
        default=None,
        description="True if the user already has emergency savings set aside, false if they "
        "said they do not, null if unknown.",
    )
    risk_tolerance: Literal["low", "medium", "high"] | None = Field(
        default=None,
        description="How a temporary 10% drop would feel: 'low' = very worried, "
        "'medium' = a bit worried, 'high' = not much. Null if unknown.",
    )
