"""Provider-agnostic chat model factory.

The LLM provider is not chosen yet: everything is read from `LLM_PROVIDER`, `LLM_MODEL` (strong
model, used by the moderator) and `LLM_MODEL_CHEAP` (cheap model, used by the two debaters).
`LLM_PROVIDER=fake` (the default) returns an offline model, so tests and the CLI demo never need
an API key. Provider packages (e.g. `langchain-anthropic`) are imported lazily and are not project
dependencies until the owner picks one.
"""

import importlib
import logging
from typing import Literal

from langchain_core.language_models import BaseChatModel

from backend.config import Settings, get_settings

logger = logging.getLogger(__name__)

Role = Literal["strong", "cheap", "judge"]

# provider -> (module, class, pip package)
PROVIDERS: dict[str, tuple[str, str, str]] = {
    "anthropic": ("langchain_anthropic", "ChatAnthropic", "langchain-anthropic"),
    "openai": ("langchain_openai", "ChatOpenAI", "langchain-openai"),
    "mistral": ("langchain_mistralai", "ChatMistralAI", "langchain-mistralai"),
    "google": ("langchain_google_genai", "ChatGoogleGenerativeAI", "langchain-google-genai"),
    "ollama": ("langchain_ollama", "ChatOllama", "langchain-ollama"),
}
KEYLESS_PROVIDERS = frozenset({"ollama"})


class LLMConfigError(RuntimeError):
    """The LLM settings are incomplete or the provider package is missing."""


def model_name(role: Role, settings: Settings) -> str:
    """Model for `role`; the cheap and judge roles fall back to the strong model when unset."""
    if role == "cheap" and settings.llm_model_cheap:
        return settings.llm_model_cheap
    if role == "judge" and settings.llm_model_judge:
        return settings.llm_model_judge
    return settings.llm_model


def _provider_class(provider: str) -> type[BaseChatModel]:
    module_name, class_name, package = PROVIDERS[provider]
    try:
        module = importlib.import_module(module_name)
    except ImportError:
        raise LLMConfigError(
            f"LLM_PROVIDER={provider} needs the '{package}' package: uv add {package}"
        ) from None
    return getattr(module, class_name)


def _ollama_options(settings: Settings) -> dict[str, object]:
    """Local server, thinking off by default, a bounded context and a generous timeout."""
    return {
        "base_url": settings.ollama_base_url,
        "reasoning": settings.llm_reasoning,
        "num_ctx": settings.llm_num_ctx,
        "num_predict": settings.llm_max_tokens,
        "keep_alive": "30m",
        "client_kwargs": {"timeout": settings.llm_timeout_seconds},
    }


def make_llm(role: Role = "strong", settings: Settings | None = None) -> BaseChatModel:
    """Chat model for `role` ("strong" = moderator, "cheap" = debaters, "judge" = safety)."""
    settings = settings or get_settings()
    provider = settings.llm_provider
    if provider == "fake":
        from backend.agents.offline import OfflineChatModel

        # An empty draft makes the graph use its template, written by code from the figures:
        # visitors never read a technical message.
        return OfflineChatModel(reply="") if settings.app_env == "prod" else OfflineChatModel()
    model = model_name(role, settings)
    if not model:
        raise LLMConfigError(f"LLM_MODEL must be set when LLM_PROVIDER={provider}")
    kwargs: dict[str, object] = {"model": model, "temperature": 0}
    if provider == "ollama":
        kwargs |= _ollama_options(settings)
    if settings.llm_api_key is not None:
        kwargs["api_key"] = settings.llm_api_key.get_secret_value()
    elif provider not in KEYLESS_PROVIDERS:
        raise LLMConfigError(f"LLM_API_KEY must be set when LLM_PROVIDER={provider}")
    return _provider_class(provider)(**kwargs)


def make_judge_llm(settings: Settings | None = None) -> BaseChatModel | None:
    """The safety judge model, or None when SAFETY_JUDGE is off or no real provider is set."""
    settings = settings or get_settings()
    if not settings.safety_judge:
        return None
    if settings.llm_provider == "fake":
        logger.warning("SAFETY_JUDGE=true is ignored with LLM_PROVIDER=fake (no model to judge)")
        return None
    return make_llm("judge", settings)
