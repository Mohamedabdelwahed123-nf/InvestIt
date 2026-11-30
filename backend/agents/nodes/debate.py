"""Debate: the cautious and growth agents (cheap model) argue in parallel.

Each one sees ONLY the calculator outputs (not the conversation) and must quote their numbers.
Their arguments feed the moderator; they are never shown to the saver unchecked.
"""

from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage

from backend.agents.facts import facts_message
from backend.agents.prompts import load_prompt
from backend.agents.state import InvesitState, Profile


def message_text(content: Any) -> str:
    """Text of a chat model reply (plain string or content blocks)."""
    if isinstance(content, str):
        return content.strip()
    return " ".join(
        block.get("text", "") if isinstance(block, dict) else str(block) for block in content
    ).strip()


async def debater(state: InvesitState, *, profile: Profile, llm: BaseChatModel) -> dict[str, Any]:
    prompt = [SystemMessage(load_prompt(f"debater_{profile}")), HumanMessage(facts_message(state))]
    reply = await llm.ainvoke(prompt)
    return {"arguments": {profile: message_text(reply.content)}}
