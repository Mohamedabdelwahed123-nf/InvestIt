"""Run Invesit on this computer with one command, for free: `uv run python -m backend.dev`.

Starts the HTTP API (port 8000) and the website (port 3000). Needs no Docker and no API key:
conversations are kept in memory, fund prices are the real CMF ones when they were downloaded
(`make cmf`) and the SAMPLE files otherwise, everyday prices, exchange prices
and news are refreshed in the background, and answers are written by a free local model through
Ollama when one is installed (otherwise by the offline keyword reader). Values already set in the
environment or in `.env` are never overridden.
"""

import csv
import json
import os
import shutil
import subprocess
import sys
import urllib.request
from collections.abc import Callable, Iterable
from datetime import date
from pathlib import Path

from backend.data.cmf_vl import REAL_DIR

ROOT = Path(__file__).resolve().parent.parent
# Fastest first: the 4B instruct build fits a 4 GB graphics card; qwen3:8b is slower. The plain
# `qwen3:4b` build is left out on purpose: it keeps thinking out loud even with thinking off.
PREFERRED_MODELS = ("qwen3:4b-instruct", "qwen3:8b", "qwen3:14b")
API_PORT = 8000
WEB_PORT = 3000
# Shorter real histories cannot replay a one-year plan over enough past periods.
MIN_REAL_DAYS = 730

FetchJson = Callable[[str], dict]


def pick_model(installed: Iterable[str]) -> str | None:
    """The first preferred chat model that Ollama has installed."""
    names = set(installed)
    return next((m for m in PREFERRED_MODELS if m in names), None)


def env_file_keys(path: Path) -> set[str]:
    """Names set in a `.env` file (comments, blank and malformed lines ignored)."""
    if not path.is_file():
        return set()
    keys = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        name, sep, _ = line.partition("=")
        name = name.strip()
        if sep and name and not name.startswith("#"):
            keys.add(name)
    return keys


def has_real_history(directory: Path = REAL_DIR) -> bool:
    """Are the CMF price files there, with at least two years of prices?"""
    path = directory / "nav_prices.csv"
    if not path.is_file():
        return False
    with path.open(encoding="utf-8", newline="") as handle:
        days = {row["date"] for row in csv.DictReader(handle)}
    if not days:
        return False
    return (date.fromisoformat(max(days)) - date.fromisoformat(min(days))).days >= MIN_REAL_DAYS


def local_defaults(
    installed: list[str] | None, taken: set[str], *, real_data: bool = False
) -> dict[str, str]:
    """Free, Docker-less settings; keys the owner already set (`taken`) are left alone."""
    model = pick_model(installed or [])
    wanted = {"CHECKPOINTER": "memory", "API_DATA": "cmf" if real_data else "sample"}
    if model:
        wanted |= {"LLM_PROVIDER": "ollama", "LLM_MODEL": model}
    else:
        wanted["LLM_PROVIDER"] = "fake"
    if "LLM_PROVIDER" in taken:  # the owner chose a provider: keep their models too
        wanted = {k: v for k, v in wanted.items() if not k.startswith("LLM_")}
    return {k: v for k, v in wanted.items() if k not in taken}


def _fetch_json(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=3) as response:  # noqa: S310 (local URL)
        return json.load(response)


def installed_models(
    fetch: FetchJson = _fetch_json, base_url: str | None = None
) -> list[str] | None:
    """Model names Ollama has installed, or None when Ollama is not reachable."""
    base = (base_url or os.environ.get("OLLAMA_BASE_URL") or "http://localhost:11434").rstrip("/")
    try:
        return [m["name"] for m in fetch(f"{base}/api/tags").get("models", [])]
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _describe(env: dict[str, str], installed: list[str] | None) -> str:
    if env.get("LLM_PROVIDER") == "ollama":
        return f"local model {env.get('LLM_MODEL')} through Ollama (free)"
    if env.get("LLM_PROVIDER", "fake") == "fake":
        hint = "Ollama is not running" if installed is None else "no qwen3 model installed"
        return f"offline keyword reader ({hint}; try: ollama pull {PREFERRED_MODELS[0]})"
    return f"{env['LLM_PROVIDER']} (from your settings)"


def main() -> int:  # pragma: no cover - starts real processes
    installed = installed_models()
    taken = set(os.environ) | env_file_keys(ROOT / ".env")
    env = {**os.environ, **local_defaults(installed, taken, real_data=has_real_history())}
    env.setdefault("NEXT_PUBLIC_API_URL", f"http://localhost:{API_PORT}")
    npm = shutil.which("npm")
    if npm is None:
        print("Node.js (npm) is needed for the website: https://nodejs.org")
        return 1
    print(f"Answers: {_describe(env, installed)}")
    print(f"Fund prices: {env.get('API_DATA', 'see .env')}")
    web_dir = ROOT / "frontend"
    if not (web_dir / "node_modules").is_dir():
        subprocess.run([npm, "install"], cwd=web_dir, check=True)  # noqa: S603
    api_cmd = [sys.executable, "-m", "uvicorn", "backend.api.main:app", "--port", str(API_PORT)]
    api = subprocess.Popen(api_cmd, cwd=ROOT, env=env)  # noqa: S603
    collectors = [
        subprocess.Popen([sys.executable, "-m", module], cwd=ROOT, env=env)  # noqa: S603
        for module in ("backend.market.refresh", "backend.bourse.refresh")
    ]
    web_cmd = [npm, "run", "dev", "--", "-p", str(WEB_PORT)]
    web = subprocess.Popen(web_cmd, cwd=web_dir, env=env)  # noqa: S603
    print(f"Invesit: http://localhost:{WEB_PORT}  (API docs: http://localhost:{API_PORT}/docs)")
    print("Press Ctrl+C to stop.")
    try:
        api.wait()
    except KeyboardInterrupt:
        pass
    finally:
        for process in (web, api, *collectors):
            process.terminate()
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
