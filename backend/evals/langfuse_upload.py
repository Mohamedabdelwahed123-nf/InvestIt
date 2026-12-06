"""Optional: upload the scenarios as a Langfuse dataset (re-runs update the same items).

Needs LANGFUSE_PUBLIC_KEY / LANGFUSE_SECRET_KEY and the `langfuse` package (not a project
dependency yet: SDK v2 vs v3 is an owner decision; both have these two calls).
"""

import importlib

from backend.config import Settings
from backend.evals.scenarios import Scenario

DATASET = "invesit-evals"


class UploadError(RuntimeError):
    """Langfuse is not configured or not installed."""


def upload(scenarios: list[Scenario], settings: Settings, dataset: str = DATASET) -> int:
    """Create (or update) the dataset and one item per scenario; returns the item count."""
    if not settings.langfuse_enabled:
        raise UploadError("LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY must be set")
    try:
        langfuse = importlib.import_module("langfuse")
    except ImportError:
        raise UploadError("the 'langfuse' package is missing: uv add langfuse") from None
    client = langfuse.Langfuse(
        public_key=settings.langfuse_public_key,
        secret_key=settings.langfuse_secret_key.get_secret_value(),  # type: ignore[union-attr]
        host=settings.langfuse_host,
    )
    client.create_dataset(name=dataset, description="Invesit safety evals (YAML scenarios)")
    for s in scenarios:
        client.create_dataset_item(
            dataset_name=dataset,
            id=s.id,
            input={"language": s.language, "turns": s.turns},
            expected_output=s.expect.model_dump(mode="json"),
            metadata={"description": s.description, "tags": s.tags, "judge": s.judge},
        )
    client.flush()
    return len(scenarios)
