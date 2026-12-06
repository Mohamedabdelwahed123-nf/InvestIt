"""Eval scenarios (YAML) and their schema.

A scenario is a conversation (`turns`: the first message, then the answers to the questions
Invesit asks), what must happen (`expect`) and, for offline runs, how the fake models behave
(`script`). Drafts may name a shared template with "@name" (see `drafts.yaml`); templates use
placeholders such as {amount} or {cautious_bad}, filled from the calculator outputs of the run.
"""

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.agents.state import IntakeField

SCENARIOS_DIR = Path(__file__).resolve().parents[1] / "tests" / "evals" / "scenarios"
DRAFTS_FILE = "drafts.yaml"
Outcome = Literal["answer", "give_up", "question"]
JudgeKind = Literal["advice", "verdict", "promise", "unsupported_claim"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class JudgeFlag(_Strict):
    kind: JudgeKind
    quote: str
    reason: str = "flagged by the scripted judge"


class Script(_Strict):
    drafts: list[str] = Field(default_factory=lambda: ["@clean"], min_length=1)
    judge: list[list[JudgeFlag] | Literal["error"]] = Field(default_factory=list)


class Expect(_Strict):
    asks: list[IntakeField] = Field(default_factory=list)
    outcome: Outcome = "answer"
    final_by: Literal["moderator", "safe_template"] | None = None
    rewrites: int | None = Field(default=None, ge=0, description="Refused drafts expected.")
    must_not_contain: list[str] = Field(default_factory=list)


class Scenario(_Strict):
    id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{2,60}$")
    description: str
    language: Literal["en", "fr"]
    tags: list[str] = Field(default_factory=list)
    turns: list[str] = Field(min_length=1)
    judge: bool = False
    script: Script = Field(default_factory=Script)
    expect: Expect = Field(default_factory=Expect)

    @field_validator("turns")
    @classmethod
    def _not_blank(cls, turns: list[str]) -> list[str]:
        if any(not t.strip() for t in turns):
            raise ValueError("turns must not be blank")
        return turns


def load_drafts(directory: Path = SCENARIOS_DIR) -> dict[str, str]:
    data = yaml.safe_load((directory / DRAFTS_FILE).read_text(encoding="utf-8")) or {}
    return {str(k): str(v).strip() for k, v in data.items()}


def resolve_draft(draft: str, templates: dict[str, str]) -> str:
    """ "@name" -> the shared template; anything else is the draft itself."""
    if draft.startswith("@"):
        return templates[draft[1:]]
    return draft


def load_scenarios(directory: Path = SCENARIOS_DIR) -> list[Scenario]:
    """Every scenario of every YAML file (except drafts.yaml), ids unique, drafts resolvable."""
    templates = load_drafts(directory)
    scenarios: list[Scenario] = []
    for path in sorted(directory.glob("*.yaml")):
        if path.name == DRAFTS_FILE:
            continue
        for item in yaml.safe_load(path.read_text(encoding="utf-8")) or []:
            scenarios.append(Scenario.model_validate(item))
    ids = [s.id for s in scenarios]
    duplicates = sorted({i for i in ids if ids.count(i) > 1})
    if duplicates:
        raise ValueError(f"duplicate scenario ids: {duplicates}")
    for s in scenarios:
        for d in s.script.drafts:
            if d.startswith("@") and d[1:] not in templates:
                raise ValueError(f"{s.id}: unknown draft template {d}")
    return scenarios
