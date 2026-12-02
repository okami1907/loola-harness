"""One measuring point for both variants: a wrapper around `requests.post`.

Records usage per LLM call, the byte-stable prefix of the request (why the cache hits or misses)
and enforces the simulated context window.
"""

from __future__ import annotations

import json
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any
from unittest import mock

import requests


class ContextOverflow(RuntimeError):
    pass


def request_parts(payload: dict[str, Any]) -> list[str]:
    """The request in prompt order: tools first, then messages one by one."""
    tools = json.dumps(payload.get("tools"), sort_keys=True)
    return [tools, *(json.dumps(m, sort_keys=True) for m in payload.get("messages", []))]


def prefix_kept(prev: list[str], cur: list[str]) -> float:
    """Share of the previous request that the current one repeats verbatim as its prefix.

    1.0 = append-only (the provider can reuse the whole cached prefix); a drop shows where the
    prefix was rewritten (compaction, changed tools) and the cache had to be rebuilt.
    """
    if not prev:
        return 0.0
    same = 0
    for a, b in zip(prev, cur, strict=False):
        if a != b:
            break
        same += len(a)
    return same / sum(map(len, prev))


@dataclass
class Meter:
    window: int | None
    records: list[dict[str, Any]] = field(default_factory=list)
    _prev: list[str] = field(default_factory=list)

    def _post(self, real_post: Any, url: str, *args: Any, **kwargs: Any) -> requests.Response:
        payload = kwargs.get("json") or {}
        parts = request_parts(payload)
        start = time.monotonic()
        resp = real_post(url, *args, **kwargs)
        usage = resp.json().get("usage", {}) if resp.ok else {}
        prompt = usage.get("prompt_tokens", 0)
        self.records.append(
            {
                "call": len(self.records) + 1,
                "status": resp.status_code,
                "tool_choice": payload.get("tool_choice"),
                "messages": len(payload.get("messages", [])),
                "prompt_tokens": prompt,
                "completion_tokens": usage.get("completion_tokens", 0),
                "cached_tokens": (usage.get("prompt_tokens_details") or {}).get("cached_tokens", 0),
                "prefix_kept": round(prefix_kept(self._prev, parts), 4),
                "latency_s": round(time.monotonic() - start, 2),
            }
        )
        self._prev = parts
        if self.window and prompt > self.window:
            raise ContextOverflow(f"prompt_tokens {prompt} > context window {self.window}")
        return resp

    @contextmanager
    def install(self) -> Iterator[Meter]:
        real_post = requests.post
        with mock.patch.object(requests, "post", lambda url, *a, **kw: self._post(real_post, url, *a, **kw)):
            yield self
