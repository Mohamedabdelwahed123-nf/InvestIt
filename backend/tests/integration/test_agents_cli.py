"""Terminal chat: offline model + the calculator MCP server started as a real stdio subprocess."""

import pytest

from backend.agents import cli
from backend.config import get_settings


def scripted_io(*answers: str):
    answers_left = list(answers)
    output: list[str] = []

    def read(prompt: str) -> str:
        if not answers_left:
            raise EOFError
        return answers_left.pop(0)

    return read, output.append, output


@pytest.fixture(autouse=True)
def offline(monkeypatch: pytest.MonkeyPatch):
    for var in ("LLM_PROVIDER", "LLM_MODEL", "LLM_API_KEY"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("LLM_PROVIDER", "fake")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_full_terminal_conversation_reaches_the_calculator() -> None:
    read, write, output = scripted_io("I have 1000 TND", "12 months", "yes", "a bit worried")
    assert cli.main(["--sample"], read=read, write=write) == 0
    text = "\n".join(output)
    assert "How long can this money stay invested" in text
    assert "Cautious plan (1000.000 TND, 12 months)" in text
    assert "bad 1057.332 TND" in text
    assert "(offline mode: no LLM provider is configured)" in text  # the moderator's answer
    assert text.rstrip().endswith("Invesit never handles your money.")


def test_end_of_input_exits_cleanly() -> None:
    read, write, output = scripted_io("I have 1000 TND")
    assert cli.main(["--sample"], read=read, write=write) == 0
    assert output[-1] == ""


def test_configuration_error_is_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    get_settings.cache_clear()
    read, write, output = scripted_io()
    assert cli.main([], read=read, write=write) == 2
    assert output[0].startswith("Configuration error: LLM_MODEL")


def test_unexpected_error_is_not_leaked(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(*args, **kwargs):
        raise RuntimeError("secret internals")

    monkeypatch.setattr(cli, "build_graph", boom)
    read, write, output = scripted_io()
    assert cli.main([], read=read, write=write) == 1
    assert output == ["Sorry, something went wrong. Nothing was computed."]


def test_render_final_answer_and_missing_simulation() -> None:
    assert cli.render({"final_answer": "bye"}) == "bye"
    plan = {"profile": "cautious", "amount_tnd": "10.000", "months": 60, "allocations": []}
    state = {
        "language": "fr",
        "plan_cautious": plan,
        "plan_growth": {**plan, "profile": "growth"},
        "sims": None,
        "calc_error": "history is too short",
        "disclaimer": "D",
    }
    text = cli.render(state)
    assert "Plan Prudent (10.000 TND, 60 mois)" in text
    assert "Pas de simulation: history is too short" in text
