"""POST /chat end to end: fake LLMs, the real calculator MCP server (SAMPLE, in memory), SSE.

The conversation memory is the LangGraph checkpointer keyed by session_id (in-memory here; the
Postgres version is in test_api_postgres.py).
"""

import time

import pytest

from backend.agents.schemas import IntakeExtraction
from backend.agents.testing import ScriptedChatModel
from backend.calculator.schemas import DISCLAIMER
from backend.tests.integration.api_helpers import api, last, resources, say
from backend.tests.integration.conftest import debaters

pytestmark = pytest.mark.anyio

DRAFT = (
    "With 1000 TND for 12 months, the cautious plan ended between 1057.332 TND and 1080.360 TND "
    "in the past; the growth plan moved more. It is up to you to weigh this."
)
STEP1 = IntakeExtraction(amount_tnd="1000")
STEP2 = IntakeExtraction(amount_tnd="1000", horizon_value="12", horizon_unit="months")
STEP3 = STEP2.model_copy(update={"has_emergency_fund": True})
COMPLETE = STEP3.model_copy(update={"risk_tolerance": "medium"})
DEBATE_NODES = ["calculate", "cautious_agent", "growth_agent", "moderator_summary"]


def app_resources(script, tools, sample_repo):
    return resources(ScriptedChatModel(responses=script), tools, sample_repo, cheap=debaters())


async def test_multi_turn_question_answer_flow(tools, sample_repo) -> None:
    res = app_resources([STEP1, STEP2, STEP3, COMPLETE, DRAFT], tools, sample_repo)
    async with api(res) as c:
        events = await say(c, "session-0001", "I have 1000 TND")
        assert [e for e, _ in events] == ["progress", "question"]
        assert events[0][1]["data"] == {"node": "intake", "step": "Reading your answers"}
        assert last(events) == (
            "question",
            {"field": "months", "question": last(events)[1]["question"], "language": "en"},
        )
        assert last(await say(c, "session-0001", "12 months"))[1]["field"] == "has_emergency_fund"
        assert last(await say(c, "session-0001", "yes"))[1]["field"] == "risk_tolerance"
        assert tools.opened == 0, "the calculator is not called before the intake is complete"

        events = await say(c, "session-0001", "a bit worried")
    nodes = [env["data"]["node"] for e, env in events if e == "progress"]
    assert nodes[:2] == ["ask", "intake"]
    assert set(DEBATE_NODES) <= set(nodes)
    assert nodes[-2:] == ["safety_check", "finalize"]
    event, answer = last(events)
    assert event == "answer"
    assert answer["answer"] == f"{DRAFT}\n\n{DISCLAIMER}"
    assert answer["disclaimer"] == DISCLAIMER
    assert answer["data_sources"] == ["SAMPLE"]
    cautious = answer["plans"]["cautious"]
    assert [(a["category"], a["amount_tnd"]) for a in cautious["allocations"]] == [
        ("bond_sicav", "800.000"),
        ("mixed_sicav", "200.000"),
    ]
    outcomes = answer["simulations"]["cautious"]["outcomes"]
    assert [o["final_value_tnd"] for o in outcomes] == ["1057.332", "1066.962", "1080.360"]
    assert tools.opened == 1


async def test_sessions_are_isolated(tools, sample_repo) -> None:
    script = [STEP1, IntakeExtraction(language="fr", amount_tnd="500"), STEP2]
    async with api(app_resources(script, tools, sample_repo)) as c:
        assert last(await say(c, "session-aaaa", "I have 1000 TND"))[1]["field"] == "months"
        fr = last(await say(c, "session-bbbb", "J'ai 500 TND"))[1]
        assert (fr["field"], fr["language"]) == ("months", "fr")
        # session A resumes its own pending question, not session B's
        assert last(await say(c, "session-aaaa", "12 months"))[1]["field"] == "has_emergency_fund"


async def test_new_message_after_an_answer_starts_a_new_turn(tools, sample_repo) -> None:
    again = COMPLETE.model_copy(update={"amount_tnd": "2000"})
    plain = "The growth plan moved more than the cautious plan. It is up to you to weigh this."
    res = app_resources([COMPLETE, DRAFT, again, plain], tools, sample_repo)
    async with api(res) as c:
        assert last(await say(c, "session-0002", "1000 TND, 12 months, ..."))[0] == "answer"
        event, answer = last(await say(c, "session-0002", "and with 2000 TND?"))
    assert event == "answer"
    assert answer["plans"]["cautious"]["amount_tnd"] == "2000.000"
    assert answer["answer"].endswith(DISCLAIMER)
    assert tools.opened == 2


async def test_give_up_ends_with_an_answer_without_plans(tools, sample_repo, monkeypatch) -> None:
    monkeypatch.setattr("backend.agents.nodes.intake.MAX_QUESTIONS", 1)
    res = app_resources([STEP1, STEP1], tools, sample_repo)
    async with api(res) as c:
        await say(c, "session-0003", "I have 1000 TND")
        event, answer = last(await say(c, "session-0003", "I don't know"))
    assert event == "answer"
    assert answer["plans"] is None
    assert answer["answer"]
    assert tools.opened == 0


async def test_graph_failure_is_an_error_event_without_internals(tools, sample_repo) -> None:
    res = app_resources([RuntimeError("secret internals at /srv/x.py")], tools, sample_repo)
    async with api(res) as c:
        response = await c.post("/chat", json={"session_id": "session-0004", "message": "hi"})
    assert response.status_code == 200
    assert "secret" not in response.text
    assert "Traceback" not in response.text
    assert "event: error" in response.text
    assert '"code": "internal_error"' in response.text


async def test_the_session_is_released_after_a_turn(tools, sample_repo) -> None:
    async with api(app_resources([STEP1, STEP2], tools, sample_repo)) as c:
        await say(c, "session-0005", "I have 1000 TND")
        await say(c, "session-0005", "12 months")  # not refused as busy


async def test_a_busy_session_is_refused(tools, sample_repo) -> None:
    async with api(app_resources([], tools, sample_repo)) as c:
        busy = c._transport.app.state.busy_sessions  # type: ignore[attr-defined]
        busy["session-0006"] = time.monotonic()
        response = await c.post("/chat", json={"session_id": "session-0006", "message": "hi"})
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "conflict"


@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({"session_id": "short", "message": "hi"}, "body.session_id"),
        ({"session_id": "bad id with spaces", "message": "hi"}, "body.session_id"),
        ({"session_id": "session-0007", "message": "   "}, "body.message"),
        ({"session_id": "session-0007", "message": "x" * 2001}, "body.message"),
        ({"session_id": "session-0007"}, "body.message"),
        ({"session_id": "session-0007", "message": "hi", "extra": 1}, "body.extra"),
    ],
)
async def test_invalid_chat_requests_are_refused(body, field, tools, sample_repo) -> None:
    async with api(app_resources([], tools, sample_repo)) as c:
        response = await c.post("/chat", json=body)
    assert response.status_code == 422
    payload = response.json()
    assert payload["success"] is False
    assert payload["data"] is None
    assert payload["error"]["code"] == "invalid_request"
    assert field in [d["field"] for d in payload["error"]["details"]]
    assert "x" * 50 not in response.text, "the input is not echoed back"


async def test_a_stale_lock_does_not_block_the_session_forever(tools, sample_repo) -> None:
    from backend.api.main import BUSY_TIMEOUT_SECONDS

    async with api(app_resources([STEP1], tools, sample_repo)) as c:
        busy = c._transport.app.state.busy_sessions  # type: ignore[attr-defined]
        busy["session-0008"] = time.monotonic() - BUSY_TIMEOUT_SECONDS - 1
        await say(c, "session-0008", "I have 1000 TND")
        assert "session-0008" not in busy
