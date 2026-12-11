"""Langfuse tracing: off without keys, SDK v3 or v2 handler with keys, warning if not installed."""

import sys
import types

import pytest

from backend.agents import tracing
from backend.config import Settings

KEYS = {"langfuse_public_key": "pk-test", "langfuse_secret_key": "sk-test"}


def settings(**values) -> Settings:
    return Settings(_env_file=None, **values)


class FakeHandler:
    def __init__(self, **kwargs) -> None:
        self.kwargs = kwargs


@pytest.fixture
def no_langfuse(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("langfuse", "langfuse.langchain", "langfuse.callback"):
        monkeypatch.setitem(sys.modules, name, None)  # import raises ImportError


def test_no_keys_means_no_callbacks() -> None:
    assert tracing.langfuse_callbacks(settings()) == []


def test_sdk_v3_handler(monkeypatch: pytest.MonkeyPatch) -> None:
    clients: list[dict] = []
    root = types.ModuleType("langfuse")
    root.Langfuse = lambda **kwargs: clients.append(kwargs)  # type: ignore[attr-defined]
    lc = types.ModuleType("langfuse.langchain")
    lc.CallbackHandler = FakeHandler  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "langfuse", root)
    monkeypatch.setitem(sys.modules, "langfuse.langchain", lc)
    (handler,) = tracing.langfuse_callbacks(settings(**KEYS, langfuse_host="http://lf:3000"))
    assert handler.kwargs == {"public_key": "pk-test"}
    assert clients == [{"public_key": "pk-test", "secret_key": "sk-test", "host": "http://lf:3000"}]


def test_sdk_v2_handler(monkeypatch: pytest.MonkeyPatch) -> None:
    cb = types.ModuleType("langfuse.callback")
    cb.CallbackHandler = FakeHandler  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "langfuse.langchain", None)
    monkeypatch.setitem(sys.modules, "langfuse.callback", cb)
    (handler,) = tracing.langfuse_callbacks(settings(**KEYS))
    assert handler.kwargs == {
        "public_key": "pk-test",
        "secret_key": "sk-test",
        "host": "http://localhost:3001",  # 3000 is the website's port
    }


def test_missing_package_only_warns(no_langfuse, caplog: pytest.LogCaptureFixture) -> None:
    assert tracing.langfuse_callbacks(settings(**KEYS)) == []
    assert "uv add langfuse" in caplog.text
    assert "sk-test" not in caplog.text
