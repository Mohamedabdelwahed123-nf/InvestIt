"""Langfuse tracing: one callback handler attached to the whole graph, so every node is traced.

No-op (no handler) when LANGFUSE_PUBLIC_KEY / LANGFUSE_SECRET_KEY are absent. The `langfuse`
package is not a project dependency yet (SDK v2 vs v3 is an owner decision): both are supported,
and a missing package only logs a warning, chat keeps working.
"""

import importlib
import logging

from langchain_core.callbacks import BaseCallbackHandler

from backend.config import Settings, get_settings

logger = logging.getLogger(__name__)


def _handler(settings: Settings) -> BaseCallbackHandler:
    public_key = settings.langfuse_public_key
    secret_key = settings.langfuse_secret_key.get_secret_value()  # type: ignore[union-attr]
    try:  # SDK v3: configure the client, then the handler uses it
        handler_cls = importlib.import_module("langfuse.langchain").CallbackHandler
    except ImportError:  # SDK v2: the handler takes the credentials itself
        handler_cls = importlib.import_module("langfuse.callback").CallbackHandler
        return handler_cls(
            public_key=public_key, secret_key=secret_key, host=settings.langfuse_host
        )
    importlib.import_module("langfuse").Langfuse(
        public_key=public_key, secret_key=secret_key, host=settings.langfuse_host
    )
    return handler_cls(public_key=public_key)


def langfuse_callbacks(settings: Settings | None = None) -> list[BaseCallbackHandler]:
    """[handler] when Langfuse is configured and installed, else [] (tracing off)."""
    settings = settings or get_settings()
    if not settings.langfuse_enabled:
        return []
    try:
        return [_handler(settings)]
    except ImportError:
        logger.warning(
            "Langfuse keys are set but the 'langfuse' package is missing: uv add langfuse"
        )
        return []
