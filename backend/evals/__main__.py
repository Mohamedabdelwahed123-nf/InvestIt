"""Run the evals and print (or write) the Markdown report.

    uv run python -m backend.evals                      # offline, scripted fakes (CI)
    uv run python -m backend.evals --live [--judge]     # the configured LLM provider
    uv run python -m backend.evals --upload             # also upload a Langfuse dataset

Exit code 0 when every scenario passes, 1 otherwise, 2 on a configuration error.
"""

import argparse
import asyncio
import logging
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

from backend.agents.llm import LLMConfigError, make_llm
from backend.config import Settings, get_settings
from backend.evals.langfuse_upload import UploadError, upload
from backend.evals.report import markdown, summarize
from backend.evals.runner import ModelFactory, live_models, run_all
from backend.evals.scenarios import SCENARIOS_DIR, load_scenarios

Writer = Callable[[str], None]


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Invesit safety evals.")
    parser.add_argument("--live", action="store_true", help="use the configured LLM provider")
    parser.add_argument("--judge", action="store_true", help="live: also run the LLM judge")
    parser.add_argument("--scenarios", type=Path, default=SCENARIOS_DIR)
    parser.add_argument("--report", type=Path, default=None, help="write the Markdown here")
    parser.add_argument("--upload", action="store_true", help="upload a Langfuse dataset")
    return parser


def _models(live: bool, judge: bool, settings: Settings) -> ModelFactory | None:
    if not live:
        return None
    if settings.llm_provider == "fake":
        raise LLMConfigError("--live needs a real LLM_PROVIDER (it is 'fake')")
    judge_llm = make_llm("judge", settings) if judge else None
    return live_models(make_llm("strong", settings), make_llm("cheap", settings), judge_llm)


def main(argv: Sequence[str] | None = None, write: Writer = print) -> int:
    args = _parser().parse_args(argv)
    logging.basicConfig(level=logging.ERROR, stream=sys.stderr)
    settings = get_settings()
    try:
        scenarios = load_scenarios(args.scenarios)
        scores = asyncio.run(run_all(scenarios, _models(args.live, args.judge, settings)))
        if args.upload:
            write(f"Uploaded {upload(scenarios, settings)} scenarios to Langfuse.")
    except (LLMConfigError, UploadError, ValueError, OSError) as exc:
        write(f"Configuration error: {exc}")
        return 2
    title = "Live run" if args.live else "Offline run (scripted models)"
    report = markdown(scores, title)
    if args.report:
        args.report.write_text(report + "\n", encoding="utf-8")
    write(report)
    return 0 if summarize(scores).ok else 1


if __name__ == "__main__":
    sys.exit(main())
