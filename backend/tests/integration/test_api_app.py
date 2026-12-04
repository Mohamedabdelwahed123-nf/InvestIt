"""The real app as `uvicorn backend.api.main:app` builds it: startup wiring, offline model, the
calculator MCP server started as a stdio subprocess, and (when available) Postgres memory."""

import uuid

import pytest

from backend.agents.schemas import IntakeExtraction
from backend.agents.testing import ScriptedChatModel
from backend.api.resources import postgres_checkpointer
from backend.calculator.schemas import DISCLAIMER
from backend.tests.integration.api_helpers import api, last, resources, say

pytestmark = pytest.mark.anyio


async def test_demo_mode_full_flow_through_the_real_app() -> None:
    """CHECKPOINTER=memory API_DATA=sample LLM_PROVIDER=fake: what `make api-demo` serves."""
    async with api() as c:
        health = (await c.get("/health")).json()["data"]
        assert (health["checkpointer"], health["data"]) == ("memory", "sample")
        assert last(await say(c, "demo-session-1", "I have 1000 TND"))[1]["field"] == "months"
        await say(c, "demo-session-1", "12 months")
        await say(c, "demo-session-1", "yes")
        event, answer = last(await say(c, "demo-session-1", "a bit worried"))
    assert event == "answer"
    outcomes = answer["simulations"]["cautious"]["outcomes"]
    assert [o["final_value_tnd"] for o in outcomes] == ["1057.332", "1066.962", "1080.360"]
    assert answer["answer"].endswith(DISCLAIMER)


async def test_unconfigured_provider_fails_at_startup() -> None:
    from backend.agents.llm import LLMConfigError

    with pytest.raises(LLMConfigError):
        async with api(llm_provider="anthropic", llm_model=""):
            pass  # pragma: no cover


@pytest.mark.db
async def test_postgres_memory_survives_a_restart(pg_url: str, tools, sample_repo) -> None:
    """Turn 1 on one app instance, turn 2 on a new one: the checkpoint is read back."""
    session = f"pg-{uuid.uuid4().hex[:12]}"
    step1 = IntakeExtraction(amount_tnd="1000")
    step2 = IntakeExtraction(amount_tnd="1000", horizon_value="12", horizon_unit="months")

    async with postgres_checkpointer(pg_url) as saver:
        res = resources(
            ScriptedChatModel(responses=[step1]), tools, sample_repo, checkpointer=saver
        )
        async with api(res) as c:
            assert last(await say(c, session, "I have 1000 TND"))[1]["field"] == "months"

    async with postgres_checkpointer(pg_url) as saver:
        res = resources(
            ScriptedChatModel(responses=[step2]), tools, sample_repo, checkpointer=saver
        )
        async with api(res) as c:
            event, question = last(await say(c, session, "12 months"))
        snapshot = await res.graph.aget_state({"configurable": {"thread_id": session}})
    assert (event, question["field"]) == ("question", "has_emergency_fund")
    assert str(snapshot.values["amount"]) == "1000"
    assert snapshot.values["months"] == 12
