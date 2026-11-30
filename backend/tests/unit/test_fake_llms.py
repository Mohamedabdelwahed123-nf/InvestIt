"""The two fake chat models: scripted (tests) and offline (CLI without a provider)."""

import pytest
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from pydantic import BaseModel

from backend.agents.offline import OFFLINE_REPLY, OfflineChatModel, offline_intake, read_answer
from backend.agents.schemas import IntakeExtraction
from backend.agents.testing import ScriptedChatModel, ScriptExhaustedError


def test_scripted_plain_and_structured_calls_in_order() -> None:
    model = ScriptedChatModel(responses=["hello", {"amount_tnd": "500"}])
    assert model.invoke("hi").content == "hello"
    out = model.with_structured_output(IntakeExtraction).invoke([HumanMessage("500 TND")])
    assert out == IntakeExtraction(amount_tnd="500")
    assert model.remaining == 0
    assert model.calls[1][0].content == "500 TND"


def test_scripted_returns_objects_as_is_and_raises_scripted_errors() -> None:
    ext = IntakeExtraction(language="fr")
    model = ScriptedChatModel(responses=[ext, RuntimeError("provider down"), {"x": 1}])
    assert model.with_structured_output(IntakeExtraction).invoke("x") is ext
    with pytest.raises(RuntimeError, match="provider down"):
        model.invoke("x")
    assert model.with_structured_output({"type": "object"}).invoke("x") == {"x": 1}


def test_scripted_exhaustion_fails_loudly() -> None:
    with pytest.raises(ScriptExhaustedError):
        ScriptedChatModel(responses=[]).invoke("x")


def test_offline_plain_call_and_unsupported_schema() -> None:
    model = OfflineChatModel()
    assert model.invoke("hi").content == OFFLINE_REPLY

    class Other(BaseModel):
        x: int

    with pytest.raises(NotImplementedError):
        model.with_structured_output(Other)


@pytest.mark.parametrize(
    ("text", "hint", "expected"),
    [
        ("I have 1,000 TND for 2 years", None, {"amount_tnd": "1000", "horizon_value": "2",
                                                "horizon_unit": "years"}),
        ("j'ai 1 500 dinars pour 18 mois", None, {"amount_tnd": "1500", "horizon_value": "18",
                                                  "horizon_unit": "months"}),
        ("5000", "amount", {"amount_tnd": "5000"}),
        ("24", "months", {"horizon_value": "24", "horizon_unit": "months"}),
        ("1,5 ans", "months", {"horizon_value": "1.5", "horizon_unit": "years"}),
        ("yes", "has_emergency_fund", {"has_emergency_fund": True}),
        ("non", "has_emergency_fund", {"has_emergency_fund": False}),
        ("I don't have an emergency fund", None, {"has_emergency_fund": False}),
        ("not much", "risk_tolerance", {"risk_tolerance": "high"}),
        ("très inquiet", "risk_tolerance", {"risk_tolerance": "low"}),
        ("a bit worried", "risk_tolerance", {"risk_tolerance": "medium"}),
        ("hello", None, {}),
    ],
)  # fmt: skip
def test_offline_reader(text: str, hint: str | None, expected: dict) -> None:
    assert read_answer(text, hint) == expected


def test_offline_intake_uses_question_hints_and_detects_french() -> None:
    messages = [
        SystemMessage("system"),
        HumanMessage("Bonjour, je veux placer 2000 dinars"),
        AIMessage("Combien de temps ?", name="ask_months"),
        HumanMessage("36"),
    ]
    ext = offline_intake(messages)
    assert ext.language == "fr"
    assert (ext.amount_tnd, ext.horizon_value, ext.horizon_unit) == ("2000", "36", "months")
    model = OfflineChatModel().with_structured_output(IntakeExtraction)
    assert model.invoke(messages) == ext
