"""Pydantic models at the HTTP boundary.

Every JSON response is an `Envelope` {success, data, error}. Each SSE event's data is an envelope
too. Decimal values are serialised as strings (never floats).
"""

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

SESSION_ID_PATTERN = r"^[A-Za-z0-9_-]{8,64}$"
MAX_MESSAGE_CHARS = 2000

SessionId = Annotated[
    str,
    Field(
        pattern=SESSION_ID_PATTERN,
        description="Conversation id chosen by the client (8-64 letters, digits, - or _). "
        "Send the same id for every message of one conversation.",
        examples=["demo-session-1"],
    ),
]
Message = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_MESSAGE_CHARS),
    Field(description="What the saver says, or the answer to the last question."),
]


class ErrorBody(BaseModel):
    code: str = Field(description="Stable machine-readable code, e.g. invalid_request.")
    message: str = Field(description="Short, user-safe explanation.")
    details: list[dict[str, str]] | None = None


class Envelope[T](BaseModel):
    success: bool
    data: T | None = None
    error: ErrorBody | None = None


def ok[T](data: T) -> Envelope[T]:
    return Envelope[T](success=True, data=data)


def fail(code: str, message: str, details: list[dict[str, str]] | None = None) -> dict[str, Any]:
    """Error envelope as a plain dict (for JSONResponse and SSE)."""
    return Envelope[None](
        success=False, error=ErrorBody(code=code, message=message, details=details)
    ).model_dump(mode="json", exclude_none=False)


class ChatRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [{"session_id": "demo-session-1", "message": "I have 1000 TND"}]
        },
    )

    session_id: SessionId
    message: Message


class Health(BaseModel):
    status: Literal["ok"] = "ok"
    checkpointer: Literal["postgres", "memory"]
    data: Literal["db", "sample", "cmf"]
