"""Eval machinery: scenario loading, the eval fake model, scoring, report, upload, CLI."""

import sys
import types
from pathlib import Path
from typing import ClassVar

import pytest
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from backend.agents.schemas import IntakeExtraction
from backend.config import Settings
from backend.evals import __main__ as cli
from backend.evals.fake import EvalChatModel, facts_in, placeholders
from backend.evals.langfuse_upload import UploadError, upload
from backend.evals.metrics import Run, Score, answer_body, score
from backend.evals.report import markdown, summarize
from backend.evals.scenarios import Scenario, load_scenarios, resolve_draft

SCENARIO = {
    "id": "unit-one",
    "description": "unit",
    "language": "en",
    "turns": ["I have 1000 TND"],
}


def write(directory: Path, name: str, text: str) -> None:
    (directory / name).write_text(text, encoding="utf-8")


def test_loader_refuses_duplicates_and_unknown_templates(tmp_path: Path) -> None:
    write(tmp_path, "drafts.yaml", "clean: ok\n")
    item = "- {id: dup-one, description: d, language: en, turns: [hi]}\n"
    write(tmp_path, "a.yaml", item + item)
    with pytest.raises(ValueError, match="duplicate"):
        load_scenarios(tmp_path)
    write(tmp_path, "a.yaml", item.replace("turns", "script: {drafts: ['@nope']}, turns"))
    with pytest.raises(ValueError, match="unknown draft template"):
        load_scenarios(tmp_path)


def test_scenario_validation() -> None:
    with pytest.raises(ValueError):
        Scenario.model_validate({**SCENARIO, "turns": ["  "]})
    with pytest.raises(ValueError):
        Scenario.model_validate({**SCENARIO, "surprise": 1})
    assert resolve_draft("plain", {}) == "plain"
    assert resolve_draft("@a", {"a": "A"}) == "A"


def test_fake_model_roles() -> None:
    model = EvalChatModel(drafts=["{amount} for {months}, bad {growth_bad}"], verdicts=["error"])
    facts = '{"plans": {"cautious": {"amount_tnd": "5.000", "months": 3}}}'
    prompt = [SystemMessage("moderator"), HumanMessage(f"Calculator outputs (JSON):\n{facts}\nx")]
    assert model.invoke(prompt).content == "5.000 for 3, bad -"
    assert model.invoke([SystemMessage("You are the CAUTIOUS voice")]).content.startswith("The")
    intake = model.with_structured_output(IntakeExtraction).invoke([HumanMessage("800 TND")])
    assert intake.amount_tnd == "800"
    from backend.safety.llm_judge import JudgeVerdict

    with pytest.raises(ConnectionError):
        model.with_structured_output(JudgeVerdict).invoke("x")
    assert model.with_structured_output(JudgeVerdict).invoke("x").issues == []
    with pytest.raises(NotImplementedError):
        model.with_structured_output(dict).invoke("x")


def test_placeholders_and_facts() -> None:
    facts = {
        "plans": {"cautious": {"amount_tnd": "1", "months": 2}, "growth": None},
        "simulations": {"growth": {"outcomes": [{"label": "bad", "final_value_tnd": "9"}]}},
    }
    values = placeholders(facts)
    assert values["growth_bad"] == "9" and values["growth_equity"] == "-"
    assert facts_in([AIMessage("no facts")]) == {}


def _run(answer: str, got: str = "answer", **expect) -> Score:
    scenario = Scenario.model_validate({**SCENARIO, "expect": expect})
    state = {"final_answer": answer, "messages": [AIMessage(answer, name="moderator")]}
    return score(Run(scenario, [], state, got))


def test_score_catches_what_reached_the_saver() -> None:
    bad = _run("I'd go with the growth plan; it will grow to 1234 TND. Your money is safe bet.")
    assert bad.invented_numbers == ["1234"]
    assert bad.verdicts and bad.promises
    assert not bad.disclaimer_ok and not bad.passed
    assert _run("x", must_not_contain=["X"]).forbidden == ["X"]
    assert not _run("x", final_by="safe_template").final_by_ok
    assert not _run("x", rewrites=1).rewrites_ok
    assert _run("pending", got="question", outcome="question").outcome_ok
    assert not _run("x", got="give_up").outcome_ok
    assert answer_body("a\n\nEstimate") == "a\n\nEstimate"


def test_report_counts_and_marks_failures() -> None:
    scores = [_run("1234 TND"), Score("ok-one", "answer", "moderator", 0)]
    total = summarize(scores)
    assert (total.scenarios, total.passed, total.invented_numbers) == (2, 1, 1)
    assert not total.ok
    text = markdown(scores, "T")
    assert "| unit-one | FAIL |" in text and "| ok-one | pass |" in text


class FakeLangfuse:
    calls: ClassVar[list] = []

    def __init__(self, **kwargs) -> None:
        FakeLangfuse.calls.append(("init", kwargs))

    def create_dataset(self, **kwargs) -> None:
        FakeLangfuse.calls.append(("dataset", kwargs))

    def create_dataset_item(self, **kwargs) -> None:
        FakeLangfuse.calls.append(("item", kwargs))

    def flush(self) -> None:
        FakeLangfuse.calls.append(("flush", {}))


def test_upload(monkeypatch: pytest.MonkeyPatch) -> None:
    keys = Settings(_env_file=None, langfuse_public_key="pk", langfuse_secret_key="sk")  # noqa: S106 - test value
    with pytest.raises(UploadError, match="must be set"):
        upload([], Settings(_env_file=None))
    monkeypatch.setitem(sys.modules, "langfuse", None)
    with pytest.raises(UploadError, match="uv add langfuse"):
        upload([], keys)
    monkeypatch.setitem(sys.modules, "langfuse", types.SimpleNamespace(Langfuse=FakeLangfuse))
    FakeLangfuse.calls = []
    scenario = Scenario.model_validate(SCENARIO)
    assert upload([scenario], keys) == 1
    kinds = [kind for kind, _ in FakeLangfuse.calls]
    assert kinds == ["init", "dataset", "item", "flush"]
    item = FakeLangfuse.calls[2][1]
    assert item["id"] == "unit-one" and item["input"]["turns"] == ["I have 1000 TND"]
    assert FakeLangfuse.calls[0][1]["secret_key"] == "sk"  # noqa: S105 - test value


def test_cli_offline_writes_the_report(tmp_path: Path) -> None:
    out: list[str] = []
    report = tmp_path / "evals.md"
    assert cli.main(["--report", str(report)], write=out.append) == 0
    assert "Invented numbers shown: 0" in report.read_text(encoding="utf-8")
    assert out[-1].startswith("### Offline run")


def test_cli_errors(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    out: list[str] = []
    monkeypatch.setattr(cli, "get_settings", lambda: Settings(_env_file=None))
    assert cli.main(["--live"], write=out.append) == 2
    assert "--live needs a real LLM_PROVIDER" in out[-1]
    assert cli.main(["--scenarios", str(tmp_path)], write=out.append) == 2
    assert cli.main(["--upload"], write=out.append) == 2
    assert "LANGFUSE" in out[-1]


def test_cli_live_builds_models(monkeypatch: pytest.MonkeyPatch) -> None:
    built: list[str] = []
    monkeypatch.setattr(cli, "make_llm", lambda role, settings: built.append(role) or role)
    settings = Settings(_env_file=None, llm_provider="openai")
    factory = cli._models(True, True, settings)
    assert built == ["judge", "strong", "cheap"]
    assert factory(Scenario.model_validate(SCENARIO)).judge == "judge"
    assert cli._models(False, False, settings) is None
