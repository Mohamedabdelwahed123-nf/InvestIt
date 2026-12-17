"""LLM factory: provider-agnostic, reads the settings, never needs a key for the fake provider."""

import sys
import types

import pytest

from backend.agents import llm as llm_module
from backend.agents.llm import LLMConfigError, make_judge_llm, make_llm, model_name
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


def test_ollama_needs_no_key_and_gets_local_options(fake_provider) -> None:
    model = make_llm("strong", settings(llm_provider="ollama", llm_model="qwen3:4b"))
    assert model.kwargs == {
        "model": "qwen3:4b",
        "temperature": 0,
        "base_url": "http://localhost:11434",
        "reasoning": False,
        "num_ctx": 8192,
        "num_predict": 1024,
        "keep_alive": "30m",
        "client_kwargs": {"timeout": 300},
    }


def test_ollama_options_come_from_the_settings(fake_provider) -> None:
    s = settings(
        llm_provider="ollama",
        llm_model="m",
        ollama_base_url="http://gpu-box:11434",
        llm_reasoning=True,
        llm_num_ctx=4096,
        llm_timeout_seconds=60,
        llm_max_tokens=500,
    )
    kwargs = make_llm("strong", s).kwargs
    assert kwargs["base_url"] == "http://gpu-box:11434"
    assert kwargs["reasoning"] is True
    assert kwargs["num_ctx"] == 4096
    assert kwargs["client_kwargs"] == {"timeout": 60}
    assert kwargs["num_predict"] == 500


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


def test_judge_role_uses_the_judge_model_or_falls_back() -> None:
    assert model_name("judge", settings(llm_model="strong", llm_model_judge="j")) == "j"
    assert model_name("judge", settings(llm_model="strong")) == "strong"


def test_judge_is_off_by_default_and_with_the_fake_provider(fake_provider) -> None:
    assert (
        make_judge_llm(settings(llm_provider="anthropic", llm_model="m", llm_api_key="k")) is None
    )
    assert make_judge_llm(settings(llm_provider="fake", safety_judge=True)) is None


def test_judge_is_built_when_enabled(fake_provider) -> None:
    judge = make_judge_llm(
        settings(
            llm_provider="anthropic",
            llm_model="strong",
            llm_model_judge="judge-model",
            llm_api_key="k",
            safety_judge=True,
        )
    )
    assert judge.kwargs["model"] == "judge-model"


def test_judge_reads_default_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(llm_module, "get_settings", lambda: settings(llm_provider="fake"))
    assert make_judge_llm() is None
