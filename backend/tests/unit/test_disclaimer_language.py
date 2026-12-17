"""The final answer ends with the disclaimer in the saver's language."""

from backend.agents.disclaimer import DISCLAIMER_FR, disclaimer_for
from backend.agents.nodes.answer import finalize
from backend.calculator.schemas import DISCLAIMER


def test_disclaimer_for_each_language() -> None:
    assert disclaimer_for("fr") == DISCLAIMER_FR
    assert disclaimer_for("en") == DISCLAIMER
    assert disclaimer_for(None) == DISCLAIMER


def test_french_answer_without_stored_disclaimer_ends_in_french() -> None:
    out = finalize({"draft": "Deux plans.", "language": "fr"})
    assert out["final_answer"].endswith(DISCLAIMER_FR)


def test_english_answer_ends_in_english() -> None:
    out = finalize({"draft": "Two plans.", "language": "en"})
    assert out["final_answer"].endswith(DISCLAIMER)
