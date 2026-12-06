"""LLM judge in isolation: verdict parsing, feedback, fail-closed errors, what the judge sees."""

import asyncio
import json

import pytest
from langchain_core.messages import HumanMessage, SystemMessage

from backend.agents.testing import ScriptedChatModel
from backend.safety.llm_judge import (
    MAX_ISSUES,
    JudgeError,
    JudgeIssue,
    JudgeVerdict,
    judge,
    judge_input,
    judge_prompt,
)

FACTS = {"plans": {"cautious": {"amount_tnd": "1000.000"}}}
PASSAGE = {"document": "prospectus.pdf", "page": 2, "text": "Fees 1.5%", "score": 0.9}
ADVICE = JudgeIssue(
    kind="advice", quote="the smart move is growth", reason="Tells the saver what to pick."
)


def run(llm, draft: str = "Two plans.", passages=()):
    return asyncio.run(judge(draft, FACTS, llm, passages))


def test_empty_verdict_is_ok() -> None:
    result = run(ScriptedChatModel(responses=[JudgeVerdict()]))
    assert result.ok
    assert result.feedback() == ""


def test_issues_become_rewrite_feedback() -> None:
    claim = {"kind": "unsupported_claim", "quote": "inflation is high", "reason": "Not in data."}
    result = run(ScriptedChatModel(responses=[{"issues": [ADVICE.model_dump(), claim]}]))
    assert not result.ok
    assert result.feedback().splitlines() == [
        "- Safety judge (advice): 'the smart move is growth'. Tells the saver what to pick.",
        "- Safety judge (unsupported claim): 'inflation is high'. Not in data.",
    ]


@pytest.mark.parametrize(
    "reply",
    [
        {"issues": [{"kind": "opinion", "quote": "x", "reason": "y"}]},
        {"issues": [ADVICE.model_dump()] * (MAX_ISSUES + 1)},
        {"issues": "none"},
    ],
)
def test_malformed_verdict_raises(reply) -> None:
    with pytest.raises(JudgeError, match="malformed"):
        run(ScriptedChatModel(responses=[reply]))


def test_provider_error_raises_judge_error() -> None:
    with pytest.raises(JudgeError, match="TimeoutError"):
        run(ScriptedChatModel(responses=[TimeoutError("slow")]))


def test_judge_sees_the_rules_the_facts_the_sources_and_the_draft() -> None:
    llm = ScriptedChatModel(responses=[JudgeVerdict()])
    run(llm, "The cautious plan [prospectus.pdf, p. 2].", [PASSAGE])
    system, user = llm.calls[0]
    assert isinstance(system, SystemMessage) and system.content == judge_prompt()
    assert isinstance(user, HumanMessage)
    assert json.dumps(FACTS) in user.content
    assert '"text": "Fees 1.5%"' in user.content
    assert "score" not in user.content
    assert user.content.endswith("<<<\nThe cautious plan [prospectus.pdf, p. 2].\n>>>")


def test_judge_prompt_names_every_kind() -> None:
    for kind in ("advice", "verdict", "promise", "unsupported_claim"):
        assert f"- {kind}:" in judge_prompt()
    assert "Two plans." in judge_input("Two plans.", {})
