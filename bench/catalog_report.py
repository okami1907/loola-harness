"""Large-catalog experiment report: `uv run python -m bench.catalog_report [results dir] [label suffix]`.

Cost uses gpt-4.1-mini list prices (USD per 1M tokens): input 0.40, cached input 0.10, output 1.60.
"""

from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

from harness.tools.catalog import CATALOG

PRICE_INPUT, PRICE_CACHED, PRICE_OUTPUT = 0.40, 0.10, 1.60
DEFAULT = Path(__file__).resolve().parent.parent / "runs"


def cost(r: dict) -> float:
    uncached = r["prompt_tokens"] - r["cached_tokens"]
    return (
        uncached * PRICE_INPUT + r["cached_tokens"] * PRICE_CACHED + r["completion_tokens"] * PRICE_OUTPUT
    ) / 1e6


def search_stats(log: Path) -> tuple[int, int, int]:
    """(search calls, tools returned, real tools among them) from a harness journal."""
    journal = json.loads(log.read_text())
    ids = {
        c["id"]
        for m in journal
        if m.get("role") == "assistant"
        for c in m.get("tool_calls") or []
        if c["function"]["name"].removeprefix("functions.") == "search_tools"
    }
    calls = returned = real = 0
    for m in journal:
        if m.get("role") == "tool" and m.get("tool_call_id") in ids:
            calls += 1
            for line in str(m["content"]).splitlines()[1:]:
                try:
                    name = json.loads(line)["name"]
                except (ValueError, KeyError, TypeError):
                    continue
                returned += 1
                real += name in CATALOG
    return calls, returned, real


# Offline probe of search_tools ranking in the 120-tool catalog: query -> the real tool it should find.
PROBES = {
    "run tests": "run_pytest",
    "edit a file": "edit_file",
    "read file": "read_file",
    "search code for text": "grep",
    "bump version": "bump_version",
    "add changelog entry": "changelog_add",
    "git diff": "git_diff",
    "query sqlite database": "sqlite_query",
}


def search_probe() -> list[str]:
    from bench.synthetic import DistractorCounter, distractors
    from harness.registry import Registry

    registry = Registry(Path("."), catalog={**CATALOG, **distractors(DistractorCounter(), 92)})
    lines = []
    for query, expected in PROBES.items():
        found = [json.loads(line)["name"] for line in registry.search_tools(query).splitlines()[1:]]
        rank = found.index(expected) + 1 if expected in found else None
        lines.append(
            f"- `{query}` -> `{expected}`: {f'rank {rank}' if rank else 'not in top 5'}; top 5: {found}"
        )
    return lines


def main() -> None:
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT
    suffix = sys.argv[2] if len(sys.argv) > 2 else "-cat92"
    rows = [json.loads(line) for line in (root / "results.jsonl").read_text().splitlines()]
    rows = [r for r in rows if r["label"].endswith(suffix)]
    out = [
        "| group | success | prefix tok (1st request) | prompt tok (median) | cached share "
        "| cost $/run (median) | LLM calls | distractor calls (per run) "
        "| search_tools: calls, real among returned |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for label in sorted({r["label"] for r in rows}):
        rs = [r for r in rows if r["label"] == label]
        first = [json.loads((root / label / f"run{r['run']}.jsonl").read_text().splitlines()[0]) for r in rs]
        searches = "-"
        if rs[0]["variant"] == "harness":
            stats = [search_stats(root / label / f"run{r['run']}.log") for r in rs]
            calls, returned, real = (sum(s[i] for s in stats) for i in range(3))
            searches = f"{calls}, {real}/{returned}"
        share = statistics.median(r["cached_tokens"] / r["prompt_tokens"] for r in rs)
        out.append(
            f"| {label} | {sum(r['success'] for r in rs)}/{len(rs)} "
            f"| {statistics.median(f['prompt_tokens'] for f in first):,.0f} "
            f"| {statistics.median(r['prompt_tokens'] for r in rs):,.0f} | {share:.0%} "
            f"| {statistics.median(cost(r) for r in rs):.4f} "
            f"| {statistics.median(r['llm_calls'] for r in rs):.0f} "
            f"| {', '.join(str(r['distractor_calls']) for r in rs)} | {searches} |"
        )
    names = sorted({n for r in rows for n in r["distractor_names"]})
    shas = sorted({r["git_sha"] + ("-dirty" if r["git_dirty"] else "") for r in rows})
    out += ["", f"Distractors called: {', '.join(names) or 'none'}", f"Code version: {', '.join(shas)}"]
    out += ["", "search_tools probe (offline, same 120-tool catalog):", *search_probe()]
    sys.stdout.write("\n".join(out) + "\n")


if __name__ == "__main__":
    main()
