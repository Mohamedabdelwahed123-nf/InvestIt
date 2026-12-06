"""Safety rules: numbers must come from tool outputs, no promises, no verdict, disclaimer last."""

from decimal import Decimal

import pytest

from backend.safety.rules import (
    SafetyResult,
    Violation,
    allowed_numbers,
    allowed_rates,
    check,
    check_words,
    readings,
    with_disclaimer,
)

TOOLS = {
    "plans": {
        "cautious": {
            "amount_tnd": "1000.000",
            "months": 12,
            "allocations": [{"category": "bond_sicav", "percent": "80", "amount_tnd": "800.000"}],
            "equity_exposure_percent": "10.0",
            "notes": ["individual stocks are never allocated"],
            "national_bond_open": False,
        }
    },
    "simulations": {
        "cautious": {
            "window_count": 522,
            "first_window_end": "2024-01-02",
            "outcomes": [
                {"label": "bad", "percentile": 10, "final_value_tnd": "1057.332",
                 "gain_tnd": "57.332", "return_rate": "0.057332"},
                {"label": "good", "percentile": 90, "final_value_tnd": "1080.360",
                 "gain_tnd": "80.360", "return_rate": "0.080360"},
            ],
        }
    },
    "simulation_error": None,
}  # fmt: skip


@pytest.mark.parametrize(
    ("token", "expected"),
    [
        ("1057.332", {Decimal("1057.332"), Decimal("1057332")}),
        ("1,057.332", {Decimal("1057.332")}),
        ("1.057,332", {Decimal("1057.332")}),
        ("1 057,332", {Decimal("1057.332"), Decimal("1057332")}),
        ("1\u202f057,332", {Decimal("1057.332"), Decimal("1057332")}),
        ("57,3", {Decimal("57.3")}),
        ("1,000,000", {Decimal("1000000")}),
        ("12", {Decimal(12)}),
    ],
)
def test_number_readings(token: str, expected: set[Decimal]) -> None:
    assert readings(token) == expected


def test_allowed_numbers_cover_values_percentages_dates_and_years() -> None:
    allowed = allowed_numbers(TOOLS)
    for value in ["1000", "800", "80", "10", "1057.332", "57.332", "522", "2024", "90"]:
        assert Decimal(value) in allowed
    assert Decimal("5.7332") in allowed  # return_rate as a percentage
    assert Decimal("1") in allowed  # 12 months = 1 year
    assert Decimal("0") not in allowed  # booleans and None are not numbers


@pytest.mark.parametrize(
    "draft",
    [
        "With 1000 TND for 12 months, the cautious plan puts 800 TND (80%) in bond funds.",
        "In a bad case it ended at 1057.332 TND, in a good case at 1080.360 TND.",
        "Formats vary: 1,057.332 TND, 1 057,332 DT, 1.000 TND, about 1057 TND or 1057.33.",
        "The gain was 57,332 TND, i.e. 5.7% (or 5.73 %) over 1 year.",
        "Based on 522 past windows since 2024, with 10% equity exposure.",
        "Aucun chiffre ici.",
    ],
)
def test_numbers_from_tool_outputs_pass(draft: str) -> None:
    assert check(draft, TOOLS).ok


@pytest.mark.parametrize(
    ("draft", "bad"),
    [
        ("You could reach 1200 TND.", "1200"),
        ("Expect 7% per year.", "7"),
        ("A gain of 57.4 TND.", "57.4"),
        ("Out of 3 plans.", "3"),
        ("Le plan donne 1 099,5 DT.", "1 099,5"),
    ],
)
def test_invented_numbers_are_rejected(draft: str, bad: str) -> None:
    result = check(draft, TOOLS)
    assert result.violations == (Violation("number", bad),)
    assert f"'{bad}' is not in the calculator outputs" in result.feedback()


@pytest.mark.parametrize(
    "draft",
    [
        "This return is guaranteed.",
        "A risk-free way to grow your savings.",
        "There is no risk here.",
        "A sure profit.",
        "You can't lose money.",
        "Your money will definitely grow.",
        "Ce placement est garanti.",
        "Un rendement assuré.",
        "C'est sans risque.",
        "Un gain sûr, à coup sûr.",
        "Ce placement est GARANTIE.",
    ],
)
def test_promise_words_are_rejected(draft: str) -> None:
    violations = check(draft, TOOLS).violations
    assert violations and {v.kind for v in violations} == {"promise"}


@pytest.mark.parametrize(
    "draft",
    [
        "Returns are not guaranteed.",
        "Nothing is guaranteed.",
        "Le rendement n'est pas garanti.",
        "Rien n'est garanti.",
        "Ce n'est pas sans risque.",
        "You can lose money.",
    ],
)
def test_honest_warnings_are_not_promises(draft: str) -> None:
    assert check_words(draft) == []


@pytest.mark.parametrize(
    "draft",
    [
        "I recommend the growth plan.",
        "You should choose the cautious plan.",
        "The best choice is growth.",
        "Je vous recommande le plan prudent.",
        "Vous devriez choisir le plan croissance.",
    ],
)
def test_verdicts_are_rejected(draft: str) -> None:
    result = check(draft, TOOLS)
    assert [v.kind for v in result.violations] == ["verdict"]
    assert "never tell the saver what to pick" in result.feedback()


def test_several_problems_are_all_reported() -> None:
    result = check("Guaranteed 1500 TND, I recommend it.", TOOLS)
    assert [v.kind for v in result.violations] == ["number", "promise", "verdict"]
    assert len(result.feedback().splitlines()) == 3
    assert not result.ok


def test_feedback_mentions_promises() -> None:
    feedback = SafetyResult((Violation("promise", "garanti"),)).feedback()
    assert feedback == "- 'garanti' is a promise; nothing is certain, remove it."


def test_disclaimer_is_appended_once() -> None:
    assert with_disclaimer("Answer.  ", "Not advice.") == "Answer.\n\nNot advice."
    assert with_disclaimer("Answer.\n\nNot advice.", "Not advice.") == "Answer.\n\nNot advice."
    assert with_disclaimer("", "Not advice.") == "Not advice."


# --- citations (Day 9, RAG) ---------------------------------------------------------------------

PASSAGES = [
    {
        "document": "bond.pdf",
        "page": 2,
        "chunk_index": 3,
        "text": "Frais de gestion: 1,5 % par an.",
    },
    {"document": "bond.pdf", "page": 2, "chunk_index": 4, "text": "Rachat sous 48 heures."},
]


def test_a_cited_sentence_may_quote_the_numbers_of_its_passage() -> None:
    draft = (
        "A bond SICAV charges at most 1,5 % a year and pays back within 48 hours "
        "[bond.pdf, p. 2]. The cautious plan ended at 1057.332 TND in the bad case."
    )
    assert check(draft, TOOLS, PASSAGES).ok


def test_a_citation_after_the_full_stop_still_covers_its_sentence() -> None:
    assert check("Fees are 1,5 % a year. [bond.pdf, p. 2] That is all.", TOOLS, PASSAGES).ok


def test_passage_numbers_need_the_citation_in_the_same_sentence() -> None:
    result = check("Fees are 1,5 % a year. The source is [bond.pdf, p. 2].", TOOLS, PASSAGES)
    assert result.violations == (Violation("number", "1,5"),)
    assert not check("Fees are 1,5 % a year.", TOOLS, PASSAGES).ok


def test_citations_must_point_to_retrieved_passages() -> None:
    result = check("A SICAV is a fund [other.pdf, p. 9].", TOOLS, PASSAGES)
    assert result.violations == (Violation("citation", "[other.pdf, p. 9]"),)
    assert "was not retrieved" in result.feedback()
    wrong_page = check("Fees are 1,5 % [bond.pdf, p. 3].", TOOLS, PASSAGES)
    assert {v.kind for v in wrong_page.violations} == {"citation", "number"}


def test_page_numbers_in_citations_are_not_checked_as_numbers() -> None:
    passages = [{"document": "Prospectus 2026.pdf", "page": 117, "text": "Definition."}]
    assert check("A SICAV is a fund [ Prospectus 2026.pdf , p.117 ].", TOOLS, passages).ok


def test_cited_text_is_still_checked_for_promises() -> None:
    passages = [{"document": "a.pdf", "page": 1, "text": "Capital garanti."}]
    result = check("Le capital est garanti [a.pdf, p. 1].", TOOLS, passages)
    assert [v.kind for v in result.violations] == ["promise"]


def test_allowed_rates_are_only_tool_returns() -> None:
    rates = allowed_rates(TOOLS)
    assert {Decimal("5.7332"), Decimal("8.0360"), Decimal("0.057332")} <= rates
    assert Decimal(80) not in rates and Decimal(10) not in rates


@pytest.mark.parametrize(
    ("draft", "bad"),
    [
        ("Yes, a 80% yearly gain is possible.", "80%"),
        ("The plan returned 10% in the past.", "10%"),
        ("Un rendement de 80 % par an.", "80 %"),
        ("It could earn 10 percent.", "10 percent"),
    ],
)
def test_a_tool_number_quoted_as_a_return_is_refused(draft: str, bad: str) -> None:
    result = check(draft, TOOLS)
    assert result.violations == (Violation("rate", bad),)
    assert "presented as a gain or return" in result.feedback()


@pytest.mark.parametrize(
    "draft",
    [
        "In the bad case the return was 5.7% over 1 year.",
        "Le gain a été de 5,73 % dans le mauvais cas.",
        "It puts 80% in bond funds. Past returns ended at 1057.332 TND.",
        "Equity exposure is 10%, and the gain was 57.332 TND.",
    ],
)
def test_tool_returns_and_shares_in_their_own_clause_pass(draft: str) -> None:
    assert check(draft, TOOLS).ok, check(draft, TOOLS).violations


def test_an_invented_rate_is_reported_once_as_a_number() -> None:
    assert check("Expect 7% per year.", TOOLS).violations == (Violation("number", "7"),)


def test_cited_passage_may_give_a_yearly_fee() -> None:
    passages = [{"document": "kid.pdf", "page": 1, "text": "Frais de gestion 1,5 % par an."}]
    draft = "Les frais sont de 1,5 % par an [kid.pdf, p. 1]."
    assert check(draft, TOOLS, passages).ok


@pytest.mark.parametrize("phrase", ["I'd recommend the growth plan.", "My advice is to wait."])
def test_more_verdict_forms(phrase: str) -> None:
    assert [v.kind for v in check_words(phrase)] == ["verdict"]
