"""Derived numbers quoted in the README, computed from per-call data: `uv run python -m bench.analyze [dir]`.

All aggregates are medians over runs of a group.
- provider misses: calls where the provider cached less than the unchanged prefix of the previous request
  (minus one 128-token block), counted only where that prefix is cacheable at all (>= 1024 tokens);
- computed with perfect cache: tokens a perfect cache would still compute (new tokens + rewritten
  prefix); for an append-only run this equals the size of the last request;
- answer headroom: smallest reserve for the reply (prompt + reserve > window) that fails every run.
"""

from __future__ import annotations

import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

DEFAULT = Path(__file__).resolve().parent.parent / "runs"
MIN_CACHEABLE = 1024
BLOCK = 128


def per_run(run_file: Path) -> dict[str, float]:
    prev, re_prefill, misses, eligible = 0, 0.0, 0, 0
    for call in map(json.loads, run_file.read_text().splitlines()):
        if call["rejected"]:
            continue
        kept = prev * call["prefix_kept"]
        re_prefill += call["prompt_tokens"] - kept
        if kept >= MIN_CACHEABLE:
            eligible += 1
            misses += call["cached_tokens"] < kept - BLOCK
        prev = call["prompt_tokens"]
    return {"re_prefill": re_prefill, "misses": misses, "eligible": eligible}


def main() -> None:
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT
    rows = [json.loads(line) for line in (root / "results.jsonl").read_text().splitlines()]
    groups: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        r.update(per_run(root / r["label"] / f"run{r['run']}.jsonl"))
        groups[r["label"]].append(r)

    out = [
        "| group | success | median calls | computed with perfect cache | provider misses "
        "| reply reserve failing all runs |",
        "|---|---|---|---|---|---|",
    ]
    for label, rs in sorted(groups.items()):
        misses, eligible = sum(r["misses"] for r in rs), sum(r["eligible"] for r in rs)
        window = rs[0]["window"]
        reserve = f"{window - min(r['peak_prompt_tokens'] for r in rs) + 1:,}" if window else "-"
        calls = statistics.median(r["llm_calls"] for r in rs)
        prefill = statistics.median(r["re_prefill"] for r in rs)
        share = misses / max(eligible, 1)
        ok = sum(r["success"] for r in rs)
        out.append(
            f"| {label} | {ok}/{len(rs)} | {calls:.0f} | {prefill:,.0f} "
            f"| {misses}/{eligible} ({share:.0%}) | {reserve} |"
        )

    out.append("")
    for (fixture, window), label_pair in sorted(_pairs(groups).items()):
        base, new = (statistics.median(r["llm_calls"] for r in groups[lbl]) for lbl in label_pair)
        bp, hp = (statistics.median(r["prompt_tokens"] for r in groups[lbl]) for lbl in label_pair)
        out.append(
            f"{fixture} @ {window}: calls {base:.0f} -> {new:.0f} ({new / base - 1:+.0%}), "
            f"prompt tokens {bp:,.0f} -> {hp:,.0f} ({hp / bp - 1:+.0%})"
        )
    for variant in ("baseline", "harness"):
        rs = [r for r in rows if r["variant"] == variant and r["window"]]
        out.append(
            f"{variant}: {sum(r['success'] for r in rs)}/{len(rs)} successful runs with a window limit"
        )
    sys.stdout.write("\n".join(out) + "\n")


def _pairs(groups: dict[str, list[dict]]) -> dict[tuple[str, int], tuple[str, str]]:
    pairs = {}
    for label, rs in groups.items():
        if rs[0]["variant"] == "baseline" and rs[0]["window"]:
            twin = label.replace("-baseline-", "-harness-")
            if twin in groups:
                pairs[(rs[0]["fixture"], rs[0]["window"])] = (label, twin)
    return pairs


if __name__ == "__main__":
    main()
