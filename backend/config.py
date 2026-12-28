"""Application settings, read from environment variables or a local .env file.

Secrets are never hard-coded: copy .env.example to .env and fill in the values.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parent.parent

LLMProvider = Literal["fake", "anthropic", "openai", "mistral", "google", "ollama"]
EmbeddingProvider = Literal["fake", "openai", "mistral", "google", "ollama"]


class Settings(BaseSettings):
    """Typed runtime configuration for the Invesit backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
    )

    app_env: Literal["dev", "test", "prod"] = "dev"

    database_url: str = Field(
        default="postgresql+psycopg://invesit:invesit@localhost:5432/invesit",
        description="SQLAlchemy URL of the Postgres 16 + pgvector database.",
    )

    test_database_url: str | None = Field(
        default=None,
        description="Throwaway database for integration tests (wiped by tests). "
        "DB tests are skipped when unset or unreachable.",
    )

    # The LLM provider is not chosen yet; "fake" keeps tests offline.
    llm_provider: LLMProvider = "fake"
    llm_model: str = Field(default="", description="Strong model (moderator).")
    llm_model_cheap: str = Field(default="", description="Cheap model (debaters).")
    llm_api_key: SecretStr | None = None

    # --- Local models through Ollama (free, no key) ---
    ollama_base_url: str = Field(
        default="http://localhost:11434", description="Ollama server for chat and embeddings."
    )
    llm_reasoning: bool = Field(
        default=False,
        description="Let thinking models (qwen3, deepseek-r1) think before answering. "
        "Off by default: much faster, and structured output stays clean.",
    )
    llm_num_ctx: int = Field(default=8192, ge=2048, description="Ollama context window.")
    llm_max_tokens: int = Field(
        default=1024,
        ge=64,
        description="Longest reply (stops small models that repeat themselves).",
    )
    llm_timeout_seconds: int = Field(
        default=300, ge=10, description="Ollama request timeout (local models can be slow)."
    )

    # --- Safety (Day 10): LLM judge after the rule-based check ---
    safety_judge: bool = Field(
        default=False,
        description="Second safety layer: an LLM judge reads every draft that passed the rules "
        "(advice, verdicts, promises, unsupported claims). Needs a real LLM provider.",
    )
    llm_model_judge: str = Field(
        default="", description="Judge model; falls back to LLM_MODEL when empty."
    )

    # --- HTTP API (Day 8) ---
    checkpointer: Literal["postgres", "memory"] = Field(
        default="postgres",
        description="Conversation memory of the API: Postgres (DATABASE_URL) or in-memory "
        "(demo only, lost on restart).",
    )
    api_data: Literal["db", "sample", "cmf"] = Field(
        default="db",
        description="Fund data served by the API: the database, the SAMPLE CSVs, or the real "
        "CMF prices built by backend.data.cmf_vl.",
    )
    market_db: Path = Field(
        default=ROOT / "backend" / "data" / "market.db",
        description="SQLite file of the price watch (everyday prices, news, votes).",
    )
    bourse_db: Path = Field(
        default=ROOT / "backend" / "data" / "bourse.db",
        description="SQLite file of the Tunis exchange (closing prices and company news).",
    )
    exchange_enabled: bool = Field(
        default=True,
        description="Serve the Tunis exchange prices. Off on a public site until IlBoursa or the "
        "exchange allows it.",
    )
    max_chats: int = Field(
        default=4,
        ge=1,
        description="Conversation turns computed at the same time (each one starts a calculator "
        "process); the others wait.",
    )
    cors_origins: list[str] = Field(
        default=["http://localhost:3000"],
        description='Allowed browser origins, JSON list, e.g. ["http://localhost:3000"].',
    )
    rate_limit_per_minute: int = Field(
        default=30, ge=1, description="Requests per minute per client IP (/health exempt)."
    )

    # --- RAG over fund prospectuses (Day 9) ---
    rag_store: Literal["none", "db"] = Field(
        default="none",
        description="Prospectus passages for the moderator: none (off) or db (pgvector).",
    )
    embedding_provider: EmbeddingProvider = Field(
        default="fake", description="Embedding provider; fake = offline hashing (tests, demo)."
    )
    embedding_model: str = Field(default="", description="Embedding model name.")
    embedding_api_key: SecretStr | None = Field(
        default=None, description="Embedding API key; falls back to LLM_API_KEY when unset."
    )
    rag_top_k: int = Field(default=4, ge=1, le=20, description="Passages per retrieve call.")

    # Self-hosted Langfuse is published on 3001: the website (Next.js) uses 3000.
    langfuse_host: str = "http://localhost:3001"
    langfuse_public_key: str | None = None
    langfuse_secret_key: SecretStr | None = None

    @model_validator(mode="after")
    def _keep_public_promises(self) -> Self:
        """The site says its prices are real and that conversations are never written to a disk."""
        if self.app_env == "prod" and self.api_data == "sample":
            raise ValueError("APP_ENV=prod cannot serve the SAMPLE funds: set API_DATA=cmf or db")
        if self.app_env == "prod" and self.checkpointer != "memory":
            raise ValueError("APP_ENV=prod keeps conversations in memory: set CHECKPOINTER=memory")
        if self.app_env == "prod" and self.langfuse_enabled:
            raise ValueError("APP_ENV=prod does not record conversations: empty LANGFUSE_* keys")
        return self

    @property
    def langfuse_enabled(self) -> bool:
        """Tracing is a no-op unless both Langfuse keys are configured."""
        return bool(self.langfuse_public_key and self.langfuse_secret_key)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the cached settings instance."""
    return Settings()
