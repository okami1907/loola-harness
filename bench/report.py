"""Build the markdown results table from runs/results.jsonl: `uv run python -m bench.report`."""

from __future__ import annotations

import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

RESULTS = Path(__file__).resolve().parent.parent / "runs" / "results.jsonl"

HEADER = (
    "| group | success | prompt tok (median) | uncached prompt tok | cached share | completion tok "
    "| LLM calls | peak prompt | compactions per run | prefix kept | wall, s | failures |\n"
    "|---|---|---|---|---|---|---|---|---|---|---|---|"
)


def median(rows: list[dict], key: str) -> float:
    return statistics.median(r[key] for r in rows)


def row(label: str, rows: list[dict]) -> str:
    ok = sum(r["success"] for r in rows)
    uncached = statistics.median(r["prompt_tokens"] - r["cached_tokens"] for r in rows)
    share = statistics.median(r["cached_tokens"] / r["prompt_tokens"] for r in rows if r["prompt_tokens"])
    kept = [r["prefix_kept_mean"] for r in rows if r.get("prefix_kept_mean") is not None]
    failures = [
        r["status"] if r["status"] != "done" else "+".join(k for k, v in r["check"].items() if not v)
        for r in rows
        if not r["success"]
    ]
    cells = [
        label,
        f"{ok}/{len(rows)}",
        f"{median(rows, 'prompt_tokens'):,.0f}",
        f"{uncached:,.0f}",
        f"{share:.0%}",
        f"{median(rows, 'completion_tokens'):,.0f}",
        f"{median(rows, 'llm_calls'):.0f}",
        f"{median(rows, 'peak_prompt_tokens'):,.0f}",
        ", ".join(str(r.get("compactions", 0)) for r in rows),
        f"{statistics.fmean(kept):.3f}" if kept else "-",
        f"{median(rows, 'wall_s'):.0f}",
        ", ".join(failures) or "-",
    ]
    return "| " + " | ".join(cells) + " |"


def main() -> None:
    groups: dict[str, list[dict]] = defaultdict(list)
    for line in RESULTS.read_text().splitlines():
        r = json.loads(line)
        if not r["label"].startswith("smoke"):
            groups[r["label"]].append(r)
    sys.stdout.write("\n".join([HEADER, *(row(k, v) for k, v in sorted(groups.items()))]) + "\n")


if __name__ == "__main__":
    main()
