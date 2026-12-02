"""Compare the "after" variant between two result series: `uv run python -m bench.compare OLD_DIR NEW_DIR`."""

from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path


def groups(root: Path) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for line in (root / "results.jsonl").read_text().splitlines():
        r = json.loads(line)
        if r["variant"] == "harness":
            r["not_executed"] = (root / r["label"] / f"run{r['run']}.log").read_text().count("Not executed:")
            out.setdefault(r["label"], []).append(r)
    return out


def main() -> None:
    old_root, new_root = Path(sys.argv[1]), Path(sys.argv[2])
    old, new = groups(old_root), groups(new_root)
    lines = [
        "| group | success | median LLM calls | median prompt tok | median 'Not executed' |",
        "|---|---|---|---|---|",
    ]
    for label in sorted(old.keys() & new.keys()):
        o, n = old[label], new[label]

        def pair(key: str, rows_o: list[dict] = o, rows_n: list[dict] = n) -> str:
            a, b = statistics.median(r[key] for r in rows_o), statistics.median(r[key] for r in rows_n)
            return f"{a:,.0f} → {b:,.0f} ({b / a - 1:+.0%})" if a else f"{a:,.0f} → {b:,.0f}"

        ok = f"{sum(r['success'] for r in o)}/{len(o)} → {sum(r['success'] for r in n)}/{len(n)}"
        lines.append(
            f"| {label} | {ok} | {pair('llm_calls')} | {pair('prompt_tokens')} | {pair('not_executed')} |"
        )
    sys.stdout.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
