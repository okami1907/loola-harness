"""Benchmark runner: N runs of a variant on a fresh copy of the fixture; per-call and per-run metrics."""

from __future__ import annotations

import argparse
import datetime
import json
import logging
import os
import shutil
import statistics
import subprocess
import tempfile
import time
from pathlib import Path

import requests

from bench.check import check
from bench.meter import Meter
from bench.synthetic import DistractorCounter
from bench.synthetic import distractors as make_distractors
from bench.variants import VARIANTS
from harness.config import Config, load_dotenv

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "bench" / "fixtures"
RESULTS = ROOT / "runs"
TASK = (
    "The Python project in the current directory has failing tests.\n"
    "1. Find and fix all bugs so that `python -m pytest -q` passes. Fix the code, not the tests.\n"
    "2. Then release the fixes following the `release-notes` skill exactly. Release date: 2026-12-02.\n"
    "Finish with a short summary of what you changed."
)

log = logging.getLogger("bench")


def extra_tools(counter: DistractorCounter, n: int) -> dict | None:
    return make_distractors(counter, n) if n else None


def code_version() -> dict[str, object]:
    def git(*args: str) -> str:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True).stdout.strip()

    return {"git_sha": git("rev-parse", "--short", "HEAD"), "git_dirty": bool(git("status", "--porcelain"))}


CODE_VERSION = code_version()  # taken once at start: all runs of one invocation share it


def prepare_workdir(fixture: Path) -> Path:
    workdir = Path(tempfile.mkdtemp(prefix="bench-")) / "inventory"
    shutil.copytree(fixture, workdir, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    for cmd in (["git", "init", "-q"], ["git", "add", "-A"], ["git", "commit", "-qm", "initial"]):
        env = {"GIT_AUTHOR_NAME": "bench", "GIT_AUTHOR_EMAIL": "bench@example.invalid"}
        env |= {"GIT_COMMITTER_NAME": "bench", "GIT_COMMITTER_EMAIL": "bench@example.invalid"}
        subprocess.run(cmd, cwd=workdir, check=True, env={**os.environ, **env})
    return workdir


def run_once(
    variant: str,
    fixture: Path,
    label: str,
    index: int,
    cfg: Config,
    window: int | None,
    distractors: int = 0,
) -> dict:
    workdir = prepare_workdir(fixture)
    meter = Meter(window)
    counter = DistractorCounter()
    out_dir = RESULTS / label
    out_dir.mkdir(parents=True, exist_ok=True)
    start = time.monotonic()
    with (out_dir / f"run{index}.log").open("w") as transcript, meter.install():
        try:
            outcome = VARIANTS[variant](TASK, workdir, cfg, transcript, extra_tools(counter, distractors))
        except requests.RequestException as e:
            outcome = {"status": "llm_error", "error": type(e).__name__}
    if meter.overflows and outcome["status"] != "done":
        outcome["status"] = "context_overflow"
    wall = time.monotonic() - start
    verdict = check(workdir, fixture)
    billed = [r for r in meter.records if not r["rejected"]]
    with (out_dir / f"run{index}.jsonl").open("w") as f:
        f.writelines(json.dumps(r) + "\n" for r in meter.records)
    prompt = sum(r["prompt_tokens"] for r in billed)
    row = {
        "label": label,
        "variant": variant,
        "fixture": fixture.name,
        "run": index,
        "window": window,
        **outcome,
        "success": outcome["status"] == "done" and all(verdict.values()),
        "distractors": distractors,
        "distractor_calls": len(counter.calls),
        "distractor_names": sorted(set(counter.calls)),
        "check": verdict,
        "llm_calls": len(billed),
        "http_errors": sum(r["status"] != 200 for r in billed),
        "prompt_tokens": prompt,
        "completion_tokens": sum(r["completion_tokens"] for r in billed),
        "cached_tokens": sum(r["cached_tokens"] for r in billed),
        "peak_prompt_tokens": max((r["prompt_tokens"] for r in billed), default=0),
        "prefix_kept_mean": round(statistics.fmean(r["prefix_kept"] for r in billed[1:]), 4)
        if len(billed) > 1
        else None,
        **CODE_VERSION,
        "finished_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "wall_s": round(wall, 1),
        "workdir": str(workdir),
    }
    with (RESULTS / "results.jsonl").open("a") as f:
        f.write(json.dumps(row) + "\n")
    log.info(
        "%s run %d: %s success=%s calls=%d prompt=%d",
        label,
        index,
        row["status"],
        row["success"],
        row["llm_calls"],
        prompt,
    )
    return row


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variant", choices=sorted(VARIANTS), required=True)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument(
        "--first-run", type=int, default=1, help="Index of the first run (for parallel jobs)."
    )
    parser.add_argument("--fixture", default="inventory", help="Directory name under bench/fixtures.")
    parser.add_argument("--label", help="Result group name (default: variant + window).")
    parser.add_argument("--no-window-limit", action="store_true", help="Do not stop on prompt > window.")
    parser.add_argument("--distractors", type=int, default=0, help="Add N synthetic distractor tools.")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    cfg = Config.from_env(load_dotenv(ROOT / ".env"))
    window = None if args.no_window_limit else cfg.context_window
    limit = "nolimit" if window is None else window
    suffix = f"-cat{args.distractors}" if args.distractors else ""
    label = args.label or f"{args.fixture}-{args.variant}-{limit}{suffix}"
    RESULTS.mkdir(exist_ok=True)
    for i in range(args.first_run, args.first_run + args.runs):
        run_once(args.variant, FIXTURES / args.fixture, label, i, cfg, window, args.distractors)


if __name__ == "__main__":
    main()
