"""Provider-agnostic embedding factory (same idea as `backend.agents.llm.make_llm`).

`EMBEDDING_PROVIDER=fake` (default) gives `HashingEmbeddings`: offline, deterministic, keyword
based (accents and case ignored). Good enough for tests and the demo; real providers are imported
lazily and are not project dependencies until the owner picks one. Anthropic has no embedding
API, so it is not offered here.
"""

import hashlib
import importlib
import math
import re
import unicodedata

from langchain_core.embeddings import Embeddings

from backend.config import Settings, get_settings

FAKE_DIM = 1024
FAKE_MODEL = f"hashing-{FAKE_DIM}"
# provider -> (module, class, pip package)
PROVIDERS: dict[str, tuple[str, str, str]] = {
    "openai": ("langchain_openai", "OpenAIEmbeddings", "langchain-openai"),
    "mistral": ("langchain_mistralai", "MistralAIEmbeddings", "langchain-mistralai"),
    "google": (
        "langchain_google_genai",
        "GoogleGenerativeAIEmbeddings",
        "langchain-google-genai",
    ),
    "ollama": ("langchain_ollama", "OllamaEmbeddings", "langchain-ollama"),
}
KEYLESS_PROVIDERS = frozenset({"ollama"})
_WORD = re.compile(r"[a-z0-9]+")


class EmbeddingConfigError(RuntimeError):
    """The embedding settings are incomplete or the provider package is missing."""


def _tokens(text: str) -> list[str]:
    plain = unicodedata.normalize("NFKD", text.lower())
    plain = "".join(c for c in plain if not unicodedata.combining(c))
    return [w for w in _WORD.findall(plain) if len(w) > 1]


class HashingEmbeddings(Embeddings):
    """Bag of words hashed into `dim` buckets, L2-normalised (cosine = dot product)."""

    def __init__(self, dim: int = FAKE_DIM) -> None:
        self.dim = dim

    def _embed(self, text: str) -> list[float]:
        vector = [0.0] * self.dim
        for token in _tokens(text):
            digest = hashlib.blake2b(token.encode(), digest_size=8).digest()
            bucket = int.from_bytes(digest[:4], "big") % self.dim
            vector[bucket] += 1.0 if digest[4] % 2 == 0 else -1.0
        norm = math.sqrt(sum(v * v for v in vector))
        return [v / norm for v in vector] if norm else vector

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)


def embedding_model_name(settings: Settings) -> str:
    """Stored with each chunk, so vectors of different models are never compared."""
    if settings.embedding_provider == "fake":
        return FAKE_MODEL
    return f"{settings.embedding_provider}:{settings.embedding_model}"


def _provider_class(provider: str) -> type[Embeddings]:
    module_name, class_name, package = PROVIDERS[provider]
    try:
        module = importlib.import_module(module_name)
    except ImportError:
        raise EmbeddingConfigError(
            f"EMBEDDING_PROVIDER={provider} needs the '{package}' package: uv add {package}"
        ) from None
    return getattr(module, class_name)


def make_embeddings(settings: Settings | None = None) -> Embeddings:
    settings = settings or get_settings()
    provider = settings.embedding_provider
    if provider == "fake":
        return HashingEmbeddings()
    if not settings.embedding_model:
        raise EmbeddingConfigError(
            f"EMBEDDING_MODEL must be set when EMBEDDING_PROVIDER={provider}"
        )
    kwargs: dict[str, object] = {"model": settings.embedding_model}
    key = settings.embedding_api_key or settings.llm_api_key
    if key is not None:
        kwargs["api_key"] = key.get_secret_value()
    elif provider not in KEYLESS_PROVIDERS:
        raise EmbeddingConfigError(
            f"EMBEDDING_API_KEY (or LLM_API_KEY) must be set when EMBEDDING_PROVIDER={provider}"
        )
    return _provider_class(provider)(**kwargs)
