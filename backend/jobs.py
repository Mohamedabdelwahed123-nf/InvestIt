"""Keep the data of a public site fresh: every collector once now, then every evening.

Run: python -m backend.jobs [--once]. One job after the other, each in its own process, so that a
site that is down or a file that cannot be read never stops the others. The API sees the new data
without a restart.
"""

import argparse
import logging
import subprocess
import sys
import time
from collections.abc import Callable, Sequence
from datetime import datetime, timedelta

from backend.bourse.refresh import TUNIS
from backend.config import Settings, get_settings

log = logging.getLogger(__name__)

RUN_AT_HOUR = 19  # after the exchange has closed and its prices are final
MAX_SECONDS = 12 * 3600  # the first download of the CMF prices takes hours


def modules(settings: Settings) -> list[str]:
    """Collectors to run, the quickest first."""
    wanted = ["backend.market.refresh"]
    if settings.exchange_enabled:
        wanted.append("backend.bourse.refresh")
    if settings.api_data == "cmf":
        wanted += ["backend.data.cmf_fetch", "backend.data.cmf_vl"]
    return wanted


def next_run(now: datetime) -> datetime:
    today = now.astimezone(TUNIS).replace(hour=RUN_AT_HOUR, minute=0, second=0, microsecond=0)
    return today if now < today else today + timedelta(days=1)


def run_module(name: str) -> int:
    command = [sys.executable, "-m", name]
    return subprocess.run(command, timeout=MAX_SECONDS, check=False).returncode  # noqa: S603


def run_all(names: Sequence[str], run: Callable[[str], int] = run_module) -> list[str]:
    """Run every job; the names of those that failed."""
    failed = []
    for name in names:
        try:
            code = run(name)
        except (OSError, subprocess.SubprocessError) as exc:
            log.error("%s stopped: %s", name, type(exc).__name__)
            code = 1
        if code:
            failed.append(name)
    log.info("Refresh done. Failed: %s", ", ".join(failed) or "none")
    return failed


def main(argv: Sequence[str] | None = None) -> int:  # pragma: no cover - endless, real processes
    parser = argparse.ArgumentParser(description="Refresh all the public data, every evening.")
    parser.add_argument("--once", action="store_true", help="run now and stop")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", stream=sys.stderr)
    names = modules(get_settings())
    while True:
        failed = run_all(names)
        if args.once:
            return 1 if failed else 0
        time.sleep(max(60.0, (next_run(datetime.now(TUNIS)) - datetime.now(TUNIS)).total_seconds()))


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
