"""Answer: moderator summary -> safety check -> final answer (or rewrite, or safe template).

The moderator (strong model) explains the trade-off with no verdict. The rule-based safety check
refuses invented numbers, promise words and verdicts; a refused draft goes back to the moderator
with the reasons, at most MAX_REWRITES times, then a template built by code from the tool outputs
is used instead. The disclaimer is always appended.

RAG (Day 9): when a `retrieve` tool is given, the moderator may call it (at most
MAX_RETRIEVE_ROUNDS rounds) for definitions from the prospectuses and must cite them; the passages
are kept in `sources` so the safety check accepts the cited text and only retrieved citations.

LLM judge (Day 10): when a `judge_llm` is given, a draft that passed the rules is also read by the
judge (advice, verdicts, promises, unsupported claims); its problems trigger a rewrite like rule
violations. If the judge call fails, the answer fails closed: the safe template is shown.
"""

import logging
from typing import Any, Literal

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import BaseTool

from backend.agents.disclaimer import disclaimer_for
from backend.agents.facts import facts_message, tool_facts
from backend.agents.nodes.debate import message_text
from backend.agents.prompts import answers, load_prompt
from backend.agents.state import PROFILES, InvesitState, Language
from backend.safety.llm_judge import JudgeError, judge
from backend.safety.rules import check, with_disclaimer

logger = logging.getLogger(__name__)

MAX_REWRITES = 2
MAX_RETRIEVE_ROUNDS = 2
ARGUMENT_TITLES = {
    "cautious": "Argument for the cautious plan",
    "growth": "Argument for the growth plan",
}


def _moderator_input(state: InvesitState) -> str:
    arguments = state.get("arguments", {})
    parts = [facts_message(state)]
    parts += [f"{ARGUMENT_TITLES[p]}:\n{arguments.get(p, '(none)')}" for p in PROFILES]
    return "\n\n".join(parts)


def _bind(llm: BaseChatModel, tool: BaseTool | None) -> BaseChatModel | None:
    """The model with the tool bound, or None if there is no tool or the model can't call tools."""
    if tool is None:
        return None
    try:
        return llm.bind_tools([tool])  # type: ignore[return-value]
    except NotImplementedError:
        return None


async def _run_tool_calls(
    reply: AIMessage, tool: BaseTool
) -> tuple[list[ToolMessage], list[dict[str, Any]]]:
    messages: list[ToolMessage] = []
    passages: list[dict[str, Any]] = []
    for call in reply.tool_calls:
        if call["name"] != tool.name:
            messages.append(
                ToolMessage(f"Unknown tool {call['name']!r}.", tool_call_id=call["id"] or "")
            )
            continue
        try:
            message = await tool.ainvoke({**call, "type": "tool_call"})
        except Exception as exc:  # bad arguments or store down: answer without sources
            logger.warning("retrieve failed, answering without sources: %s", type(exc).__name__)
            message = ToolMessage(
                "The search failed; answer without sources.",
                tool_call_id=call["id"] or "",
                status="error",
            )
        messages.append(message)
        passages += message.artifact or []
    return messages, passages


async def draft_with_retrieval(
    llm: BaseChatModel, prompt: list[BaseMessage], tool: BaseTool | None
) -> tuple[str, list[dict[str, Any]]]:
    """Moderator draft; tool calls to `retrieve` are executed and fed back (bounded rounds)."""
    model = _bind(llm, tool)
    if model is None or tool is None:
        reply = await llm.ainvoke(prompt)
        return message_text(reply.content), []
    messages, passages = list(prompt), []
    for _ in range(MAX_RETRIEVE_ROUNDS):
        reply = await model.ainvoke(messages)
        if not reply.tool_calls:
            return message_text(reply.content), passages
        results, found = await _run_tool_calls(reply, tool)
        messages += [reply, *results]
        passages += found
    reply = await model.ainvoke(messages)  # last round: tool calls are ignored
    return message_text(reply.content), passages


def _merge_sources(old: list[dict[str, Any]], new: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen = {(p["document"], p["chunk_index"]): p for p in [*old, *new]}
    return list(seen.values())


def _system_prompt(with_tool: bool) -> str:
    text = load_prompt("moderator_system")
    return f"{text}\n\n{load_prompt('moderator_sources')}" if with_tool else text


async def moderator_summary(
    state: InvesitState, *, llm: BaseChatModel, retrieve: BaseTool | None = None
) -> dict[str, Any]:
    """Draft the answer; on a rewrite, the refused draft and the reasons are shown."""
    prompt: list[BaseMessage] = [
        SystemMessage(_system_prompt(retrieve is not None)),
        HumanMessage(_moderator_input(state)),
    ]
    update: dict[str, Any] = {}
    feedback = state.get("safety_feedback")
    if feedback:
        rewrite = load_prompt("moderator_rewrite").format(draft=state["draft"], feedback=feedback)
        prompt.append(HumanMessage(rewrite))
        update["rewrites"] = state.get("rewrites", 0) + 1
    draft, passages = await draft_with_retrieval(llm, prompt, retrieve)
    sources = _merge_sources(state.get("sources") or [], passages)
    return {**update, "draft": draft, "sources": sources}


async def safety_check(
    state: InvesitState, *, judge_llm: BaseChatModel | None = None
) -> dict[str, Any]:
    """Rules first; the LLM judge (if configured) only reads drafts the rules accepted."""
    draft = (state.get("draft") or "").strip()
    if not draft:
        return {"safety_feedback": "- The answer is empty."}
    facts, sources = tool_facts(state), state.get("sources") or []
    result = check(draft, facts, sources)
    if not result.ok or judge_llm is None:
        return {"safety_feedback": None if result.ok else result.feedback()}
    try:
        verdict = await judge(draft, facts, judge_llm, sources)
    except JudgeError as exc:
        logger.warning("safety judge unavailable, using the safe template: %s", exc)
        return {"safety_feedback": "- The safety judge failed.", "judge_failed": True}
    return {"safety_feedback": None if verdict.ok else verdict.feedback()}


def route_after_safety(
    state: InvesitState,
) -> Literal["finalize", "moderator_summary", "safe_answer"]:
    if not state.get("safety_feedback"):
        return "finalize"
    if state.get("judge_failed"):
        return "safe_answer"
    if state.get("rewrites", 0) < MAX_REWRITES:
        return "moderator_summary"
    return "safe_answer"


def _final(state: InvesitState, text: str, name: str) -> dict[str, Any]:
    disclaimer = state.get("disclaimer") or disclaimer_for(state.get("language"))
    answer = with_disclaimer(text, disclaimer)
    return {"final_answer": answer, "messages": [AIMessage(answer, name=name)]}


def finalize(state: InvesitState) -> dict[str, Any]:
    return _final(state, state["draft"] or "", "moderator")


def _plan_line(plan: dict[str, Any], texts: dict, labels: dict) -> str:
    allocations = ", ".join(
        texts["allocation"].format(
            amount=a["amount_tnd"],
            category=labels.get(a["category"], a["category"]),
            percent=a["percent"],
        )
        for a in plan["allocations"]
    )
    name = texts[plan["profile"]]
    return texts["plan"].format(
        name=name, allocations=allocations, equity=plan["equity_exposure_percent"]
    )


def _outcome_line(sim: dict[str, Any], texts: dict) -> str:
    values = {o["label"]: o["final_value_tnd"] for o in sim["outcomes"]}
    return texts["outcomes"].format(
        name=texts[sim["profile"]], windows=sim["window_count"], **values
    )


def safe_template(state: InvesitState) -> str:
    """Neutral answer written by code only: every number is a calculator output."""
    language: Language = state.get("language", "en")
    texts, labels = answers()["template"][language], answers()["categories"][language]
    plans = [state["plan_cautious"], state["plan_growth"]]
    lines = [texts["intro"].format(amount=plans[0]["amount_tnd"], months=plans[0]["months"])]
    lines += [_plan_line(plan, texts, labels) for plan in plans]
    sims = state.get("sims")
    if sims:
        lines += [_outcome_line(sims[p], texts) for p in PROFILES if p in sims]
    else:
        lines.append(texts["no_simulation"].format(reason=state.get("calc_error") or "-"))
    lines.append(texts["outro"])
    return "\n".join(lines)


def safe_answer(state: InvesitState) -> dict[str, Any]:
    return _final(state, safe_template(state), "safe_template")
