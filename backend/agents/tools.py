"""Access to the calculator MCP tools through langchain-mcp-adapters.

A `ToolsProvider` opens an MCP session and yields the calculator tools by name. Production
starts the calculator server as a stdio subprocess; tests pass an in-memory session instead.
"""

import sys
import uuid
from collections.abc import AsyncIterator, Callable, Mapping
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from typing import Any

from langchain_core.messages import ToolMessage
from langchain_core.tools import BaseTool
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_mcp_adapters.tools import load_mcp_tools
from mcp import ClientSession

ToolsProvider = Callable[[], AbstractAsyncContextManager[Mapping[str, BaseTool]]]
SERVER = "calculator"


class CalculatorToolError(RuntimeError):
    """A calculator tool refused the request (its short, user-safe message)."""


async def tools_from_session(session: ClientSession) -> dict[str, BaseTool]:
    return {tool.name: tool for tool in await load_mcp_tools(session, server_name=SERVER)}


def stdio_tools_provider(
    *, sample: bool = False, cmf: bool = False, db_url: str | None = None
) -> ToolsProvider:
    """Provider that starts `python -m backend.calculator.mcp_server` over stdio per session.

    The database URL (it holds the password) goes through the child's environment, never its
    command line, which any local user can read with `ps`.
    """
    args = ["-m", "backend.calculator.mcp_server", "--log-level", "WARNING"]
    if sample:
        args.append("--sample")
    elif cmf:
        args.append("--cmf")
    connection: dict[str, Any] = {"transport": "stdio", "command": sys.executable, "args": args}
    if db_url:
        connection["env"] = {"DATABASE_URL": db_url}
    client = MultiServerMCPClient({SERVER: connection})  # type: ignore[dict-item]

    @asynccontextmanager
    async def provider() -> AsyncIterator[Mapping[str, BaseTool]]:
        async with client.session(SERVER) as session:
            yield await tools_from_session(session)

    return provider


def _text(message: ToolMessage) -> str:
    if isinstance(message.content, str):
        return message.content
    return " ".join(
        block.get("text", "") for block in message.content if isinstance(block, dict)
    ).strip()


async def call_tool(tools: Mapping[str, BaseTool], name: str, args: dict) -> dict[str, Any]:
    """Call one calculator tool and return its structured JSON output."""
    call = {"type": "tool_call", "id": f"call_{uuid.uuid4().hex}", "name": name, "args": args}
    message = await tools[name].ainvoke(call)
    if message.status == "error":
        raise CalculatorToolError(_text(message).removeprefix(f"Error executing tool {name}: "))
    artifact = message.artifact or {}
    if "structured_content" not in artifact:
        raise CalculatorToolError(f"{name} returned no structured output")
    return artifact["structured_content"]
