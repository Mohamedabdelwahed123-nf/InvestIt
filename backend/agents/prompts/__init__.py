"""Prompt and question texts, kept as files next to this module."""

import tomllib
from functools import cache
from pathlib import Path

from backend.agents.state import IntakeField, Language

PROMPTS_DIR = Path(__file__).parent


@cache
def load_prompt(name: str) -> str:
    """Text of `prompts/<name>.md`."""
    return (PROMPTS_DIR / f"{name}.md").read_text(encoding="utf-8").strip()


@cache
def _questions() -> dict:
    return tomllib.loads((PROMPTS_DIR / "questions.toml").read_text(encoding="utf-8"))


def question(field: IntakeField, language: Language, *, invalid: bool = False) -> str:
    """The one question to ask for `field`, prefixed by why the last value was refused."""
    texts = _questions()
    text = texts[field][language]
    if invalid and field in texts["invalid"]:
        text = f"{texts['invalid'][field][language]} {text}"
    return text


def give_up_message(language: Language) -> str:
    return _questions()["give_up"][language]


@cache
def answers() -> dict:
    """Safe template texts and category labels (`prompts/answers.toml`)."""
    return tomllib.loads((PROMPTS_DIR / "answers.toml").read_text(encoding="utf-8"))
