"""LLM factory: provider-agnostic, reads the settings, never needs a key for the fake provider."""

import sys
import types

import pytest

from backend.agents import llm as llm_module
from backend.agents.llm import LLMConfigError, make_llm, model_name
from backend.agents.offline import OfflineChatModel
from backend.config import Settings


def settings(**values) -> Settings:
    return Settings(_env_file=None, **values)


class Recorder:
    """Stands in for a provider chat model class and records its kwargs."""

    def __init__(self, **kwargs) -> None:
        self.kwargs = kwargs


@pytest.fixture
def fake_provider(monkeypatch: pytest.MonkeyPatch) -> None:
    for module_name, class_name, _ in llm_module.PROVIDERS.values():
        module = types.ModuleType(module_name)
        setattr(module, class_name, Recorder)
        monkeypatch.setitem(sys.modules, module_name, module)


def test_fake_provider_is_offline() -> None:
    assert isinstance(make_llm("strong", settings(llm_provider="fake")), OfflineChatModel)
    assert isinstance(make_llm("cheap", settings(llm_provider="fake")), OfflineChatModel)


def test_default_settings_are_read(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(llm_module, "get_settings", lambda: settings(llm_provider="fake"))
    assert isinstance(make_llm(), OfflineChatModel)


def test_cheap_model_falls_back_to_strong() -> None:
    assert model_name("cheap", settings(llm_model="big")) == "big"
    assert model_name("cheap", settings(llm_model="big", llm_model_cheap="small")) == "small"
    assert model_name("strong", settings(llm_model="big", llm_model_cheap="small")) == "big"


@pytest.mark.parametrize("provider", ["anthropic", "openai", "mistral", "google"])
def test_real_provider_gets_model_and_key(fake_provider, provider: str) -> None:
    s = settings(llm_provider=provider, llm_model="big", llm_model_cheap="small", llm_api_key="k1")
    strong, cheap = make_llm("strong", s), make_llm("cheap", s)
    assert strong.kwargs == {"model": "big", "temperature": 0, "api_key": "k1"}
    assert cheap.kwargs["model"] == "small"


def test_ollama_needs_no_key(fake_provider) -> None:
    model = make_llm("strong", settings(llm_provider="ollama", llm_model="llama"))
    assert model.kwargs == {"model": "llama", "temperature": 0}


def test_missing_model_is_a_clear_error() -> None:
    with pytest.raises(LLMConfigError, match="LLM_MODEL"):
        make_llm("strong", settings(llm_provider="anthropic", llm_api_key="k"))


def test_missing_key_is_a_clear_error() -> None:
    with pytest.raises(LLMConfigError, match="LLM_API_KEY"):
        make_llm("strong", settings(llm_provider="openai", llm_model="m"))


def test_missing_package_names_it_without_leaking_the_key(monkeypatch) -> None:
    monkeypatch.setitem(sys.modules, "langchain_mistralai", None)  # import fails
    s = settings(llm_provider="mistral", llm_model="m", llm_api_key="secret-key-123")
    with pytest.raises(LLMConfigError, match="langchain-mistralai") as info:
        make_llm("strong", s)
    assert "secret-key-123" not in str(info.value)
