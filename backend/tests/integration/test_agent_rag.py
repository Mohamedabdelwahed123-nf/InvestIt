"""The moderator may call `retrieve` for definitions and must cite them; the safety check accepts
only cited, retrieved text. Fake LLMs, real calculator MCP server on SAMPLE, in-memory chunk store.
"""

from typing import Any

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from backend.agents.graph import build_graph
from backend.agents.nodes.answer import MAX_RETRIEVE_ROUNDS, draft_with_retrieval
from backend.agents.testing import KeyedChatModel, ScriptedChatModel
from backend.calculator.schemas import DISCLAIMER
from backend.rag.embeddings import FAKE_MODEL, HashingEmbeddings
from backend.rag.ingest import ingest_pages
from backend.rag.retrieve import Retriever, make_retrieve_tool
from backend.rag.store import InMemoryChunkStore
from backend.tests.integration.conftest import debaters
from backend.tests.integration.test_agent_debate import GOOD_DRAFT, SCENARIO, USER

pytestmark = pytest.mark.anyio

BOND_PAGE = (
    "Une SICAV obligataire investit surtout en obligations. Le rachat est possible chaque jour "
    "ouvrable. Frais de gestion maximum: 1,5 % TTC par an."
)
CITED = f"{GOOD_DRAFT} A bond SICAV charges at most 1,5 % a year [bond.pdf, p. 2]."
BAD_CITATION = f"{GOOD_DRAFT} A bond SICAV charges at most 1,5 % a year [other.pdf, p. 1]."


@pytest.fixture
def retrieve_tool():
    store = InMemoryChunkStore()
    ingest_pages("bond.pdf", ["Sommaire", BOND_PAGE], store, HashingEmbeddings(), FAKE_MODEL)
    return make_retrieve_tool(Retriever(store, HashingEmbeddings(), FAKE_MODEL, k=1))


def lookup(query: str = "frais SICAV obligataire", call_id: str = "c1") -> AIMessage:
    return AIMessage("", tool_calls=[{"name": "retrieve", "args": {"query": query}, "id": call_id}])


async def run(strong: list[Any], tools, retrieve) -> dict:
    llm = ScriptedChatModel(responses=[SCENARIO, *strong])
    graph = build_graph(
        strong_llm=llm, cheap_llm=debaters(), tools=tools, retrieve=retrieve, callbacks=[]
    )
    result = await graph.ainvoke(
        {"messages": [HumanMessage(USER)]}, {"configurable": {"thread_id": "rag"}}
    )
    assert llm.remaining == 0
    return {**result, "_llm": llm}


async def test_moderator_retrieves_cites_and_passes_the_safety_check(tools, retrieve_tool) -> None:
    result = await run([lookup(), CITED], tools, retrieve_tool)
    assert result["final_answer"] == f"{CITED}\n\n{DISCLAIMER}"
    assert [(s["document"], s["page"]) for s in result["sources"]] == [("bond.pdf", 2)]
    llm = result["_llm"]
    assert [t.name for t in llm.bound_tools] == ["retrieve"]
    system = llm.calls[1][0].content
    assert "[prospectus.pdf, p. 3]" in system  # the citation rule is in the prompt
    tool_reply = llm.calls[2][-1]
    assert isinstance(tool_reply, ToolMessage)
    assert tool_reply.content.startswith("[bond.pdf, p. 2] Une SICAV obligataire")


async def test_a_citation_that_was_not_retrieved_is_rewritten(tools, retrieve_tool) -> None:
    result = await run([lookup(), BAD_CITATION, CITED], tools, retrieve_tool)
    assert result["rewrites"] == 1
    assert result["final_answer"].startswith(CITED)
    rewrite_prompt = result["_llm"].calls[3][-1].content
    assert "[other.pdf, p. 1]' was not retrieved" in rewrite_prompt


async def test_numbers_from_a_passage_need_a_retrieval(tools) -> None:
    """Without a retrieve tool the same cited fee is an invented number -> rewrite."""
    result = await run([CITED, GOOD_DRAFT], tools, None)
    assert result["rewrites"] == 1
    assert result["final_answer"] == f"{GOOD_DRAFT}\n\n{DISCLAIMER}"
    assert result.get("sources") == []


async def test_tool_rounds_are_bounded_and_unknown_tools_answered(retrieve_tool) -> None:
    unknown = AIMessage("", tool_calls=[{"name": "web_search", "args": {}, "id": "x"}])
    replies = [unknown] + [lookup(call_id=f"c{i}") for i in range(MAX_RETRIEVE_ROUNDS)]
    llm = ScriptedChatModel(responses=[*replies[:MAX_RETRIEVE_ROUNDS], replies[-1]])
    llm.responses[-1] = AIMessage("Final text.", tool_calls=replies[-1].tool_calls)
    draft, passages = await draft_with_retrieval(llm, [HumanMessage("hi")], retrieve_tool)
    assert draft == "Final text."  # last round: further tool calls are ignored
    assert len(passages) == MAX_RETRIEVE_ROUNDS - 1
    assert "Unknown tool 'web_search'" in llm.calls[1][-MAX_RETRIEVE_ROUNDS + 1].content


async def test_a_model_without_tool_calling_drafts_without_retrieval(retrieve_tool) -> None:
    llm = KeyedChatModel(responses={"": "Plain draft."})
    draft, passages = await draft_with_retrieval(llm, [HumanMessage("hi")], retrieve_tool)
    assert (draft, passages) == ("Plain draft.", [])


async def test_a_failing_retrieve_does_not_kill_the_answer(tools) -> None:
    class Broken:
        name = "retrieve"

        async def ainvoke(self, call: dict) -> ToolMessage:
            raise ConnectionError("vector store down")

    llm = ScriptedChatModel(responses=[lookup(), GOOD_DRAFT])
    draft, passages = await draft_with_retrieval(llm, [HumanMessage("q")], Broken())  # type: ignore[arg-type]
    assert draft == GOOD_DRAFT and passages == []
    tool_reply = llm.calls[1][-1]
    assert tool_reply.status == "error"
    assert "vector store" not in tool_reply.content
