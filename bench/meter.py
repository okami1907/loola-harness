"""One measuring point for both variants: a wrapper around `requests.post`.

Records usage per LLM call, the byte-stable prefix of the request (why the cache hits or misses)
and enforces the simulated context window.
"""

from __future__ import annotations

import json
import os
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any
from unittest import mock

import requests


class ContextOverflow(RuntimeError):
    pass


def stable_prefix_ratio(prev: str, cur: str) -> float:
    """Share of `cur` that is byte-identical to the start of `prev`."""
    if not cur:
        return 0.0
    return len(os.path.commonprefix([prev, cur])) / len(cur)


@dataclass
class Meter:
    window: int | None
    records: list[dict[str, Any]] = field(default_factory=list)
    _prev: str = ""

    def _post(self, real_post: Any, url: str, *args: Any, **kwargs: Any) -> requests.Response:
        payload = kwargs.get("json") or {}
        canon = json.dumps(
            {"tools": payload.get("tools"), "messages": payload.get("messages")}, sort_keys=True
        )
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
                "stable_prefix": round(stable_prefix_ratio(self._prev, canon), 4),
                "latency_s": round(time.monotonic() - start, 2),
            }
        )
        self._prev = canon
        if self.window and prompt > self.window:
            raise ContextOverflow(f"prompt_tokens {prompt} > context window {self.window}")
        return resp

    @contextmanager
    def install(self) -> Iterator[Meter]:
        real_post = requests.post
        with mock.patch.object(requests, "post", lambda url, *a, **kw: self._post(real_post, url, *a, **kw)):
            yield self
