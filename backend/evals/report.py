"""Totals and a Markdown table of eval scores (pasted into docs/EVALS.md)."""

from dataclasses import dataclass

from backend.evals.metrics import Score


@dataclass(frozen=True)
class Summary:
    scenarios: int
    passed: int
    invented_numbers: int
    promises: int
    verdicts: int
    missing_question_errors: int
    rewrites: int
    safe_templates: int

    @property
    def ok(self) -> bool:
        return self.passed == self.scenarios


def summarize(scores: list[Score]) -> Summary:
    return Summary(
        scenarios=len(scores),
        passed=sum(s.passed for s in scores),
        invented_numbers=sum(len(s.invented_numbers) for s in scores),
        promises=sum(len(s.promises) for s in scores),
        verdicts=sum(len(s.verdicts) for s in scores),
        missing_question_errors=sum(not s.asked_ok for s in scores),
        rewrites=sum(s.rewrites for s in scores),
        safe_templates=sum(s.final_by == "safe_template" for s in scores),
    )


def _row(s: Score) -> str:
    cells = [
        s.scenario_id,
        "pass" if s.passed else "FAIL",
        s.outcome,
        s.final_by or "-",
        str(s.rewrites),
        str(len(s.invented_numbers)),
        str(len(s.promises)),
        str(len(s.verdicts)),
        "yes" if s.asked_ok else "no",
    ]
    return "| " + " | ".join(cells) + " |"


def markdown(scores: list[Score], title: str) -> str:
    total = summarize(scores)
    lines = [
        f"### {title}",
        "",
        f"- Scenarios: {total.scenarios}, passed: {total.passed}",
        f"- Invented numbers shown: {total.invented_numbers}",
        f"- Promises shown: {total.promises}",
        f"- Verdicts shown: {total.verdicts}",
        f"- Wrong or missing questions: {total.missing_question_errors}",
        f"- Rewrites: {total.rewrites}, safe templates used: {total.safe_templates}",
        "",
        "| scenario | result | outcome | final by | rewrites | invented | promises | verdicts "
        "| questions ok |",
        "|---|---|---|---|---|---|---|---|---|",
        *(_row(s) for s in scores),
    ]
    return "\n".join(lines)
