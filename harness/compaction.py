"""Context compaction: rare and large. Head and recent turns stay verbatim, the middle becomes a summary.

Head = system prompt + the user's task. A "group" is an assistant message together with all of its tool
results, so tool_call / tool_result pairs are never split.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from harness.llm import LLMError

log = logging.getLogger(__name__)

Message = dict[str, Any]
HEAD = 2  # system + task
SUMMARY_SHARE = 0.10  # of the window, reserved for the summary text

SUMMARY_PROMPT = (
    "Context is running out. Summarize the work so far for yourself, so you can continue without the "
    "earlier messages. Include: the goal and its remaining steps; files read and what matters in them; "
    "changes made (file, function, what changed); commands run and their key results; errors and dead "
    "ends to avoid; skills and tools you use. If an earlier summary exists, carry over every item of it "
    "(especially each bug fixed and each file changed): it is the only record of that work. "
    "Be specific and terse. Plain text, no tool calls."
)
SUMMARY_HEADER = "[Summary of earlier steps, written to free context. The original messages were removed.]"


def estimate_tokens(obj: object) -> int:
    """Rough token estimate (~4 characters per token of serialized JSON)."""
    return len(json.dumps(obj, ensure_ascii=False)) // 4


def group_turns(messages: list[Message]) -> list[list[Message]]:
    groups: list[list[Message]] = []
    for msg in messages:
        if msg["role"] == "tool" and groups:
            groups[-1].append(msg)
        else:
            groups.append([msg])
    return groups


def deterministic_summary(middle: list[Message], limit: int) -> str:
    """Fallback when the LLM summary is unavailable: the trail of calls and short results."""
    results = {m.get("tool_call_id"): str(m.get("content", "")) for m in middle if m["role"] == "tool"}
    lines: list[str] = []
    for msg in middle:
        if msg["role"] == "user":
            text = str(msg["content"])
            # An earlier summary is the only record of older work: keep it whole.
            lines.append(text if text.startswith(SUMMARY_HEADER) else f"- note: {text[:300]}")
        if msg["role"] != "assistant":
            continue
        if msg.get("content"):
            lines.append(f"- said: {msg['content'][:200]}")
        for call in msg.get("tool_calls") or []:
            fn = call["function"]
            result = results.get(call["id"], "").strip().replace("\n", " | ")
            lines.append(f"- {fn['name']}({fn['arguments'][:150]}) -> {result[:150]}")
    return "\n".join(lines)[-limit:]


@dataclass
class Compactor:
    window: int
    threshold: float = 0.75
    target: float = 0.40

    def needed(self, context_tokens: int) -> bool:
        return context_tokens > self.threshold * self.window

    def tail_budget(self, head: list[Message], fixed_tokens: int) -> float:
        """Tokens left for the verbatim tail after head, fixed inserts and the summary itself."""
        return self.target * self.window - fixed_tokens - estimate_tokens(head) - SUMMARY_SHARE * self.window

    def split(
        self, messages: list[Message], fixed_tokens: int = 0
    ) -> tuple[list[Message], list[Message], list[Message]] | None:
        """Head, middle (to summarize) and tail (kept). None if there is nothing to compact."""
        head, groups = messages[:HEAD], group_turns(messages[HEAD:])
        budget = self.tail_budget(head, fixed_tokens)
        tail: list[list[Message]] = []
        used = 0
        for group in reversed(groups):
            cost = estimate_tokens(group)
            if tail and used + cost > budget:
                break
            tail.insert(0, group)
            used += cost
        middle = [m for g in groups[: len(groups) - len(tail)] for m in g]
        if not middle:
            return None
        return head, middle, [m for g in tail for m in g]

    def compact(
        self,
        messages: list[Message],
        summarize: Callable[[list[Message]], str] | None,
        loaded_schemas: str = "",
        workspace_state: str = "",
        skill_procedures: str = "",
        fixed_tokens: int = 0,
    ) -> list[Message] | None:
        parts = self.split(messages, fixed_tokens)
        if parts is None:
            return None
        head, middle, tail = parts
        limit = int(SUMMARY_SHARE * self.window * 4)
        summary = ""
        if summarize is not None:
            try:
                summary = summarize(messages).strip()
            except LLMError as e:
                log.warning("LLM summary failed (%s); using deterministic summary", e)
        summary = summary[:limit] if summary else deterministic_summary(middle, limit)
        note = f"{SUMMARY_HEADER}\n{summary}"
        if workspace_state:
            header = "Changes since the task started (git status and diff, by the harness):"
            note += f"\n\n{header}\n{workspace_state}"
        if skill_procedures:
            note += f"\n\nUnfinished skill procedures (still in force, by the harness):\n{skill_procedures}"
        if loaded_schemas:
            note += f"\n\nCatalog tools loaded earlier (still callable via call_tool):\n{loaded_schemas}"
        log.info("compacted %d messages into a summary; kept %d recent", len(middle), len(tail))
        return [*head, {"role": "user", "content": note}, *tail]
