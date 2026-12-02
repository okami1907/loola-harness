"""OpenAI-compatible chat client with a timeout and retries on transient failures."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Protocol

import requests

from harness.config import Config

log = logging.getLogger(__name__)
RETRY_STATUS = {408, 409, 429, 500, 502, 503, 504}


class LLMError(RuntimeError):
    """The LLM call failed for good (non-retryable status, retries exhausted, malformed response)."""


@dataclass
class Completion:
    message: dict[str, Any]
    usage: dict[str, Any] = field(default_factory=dict)

    @property
    def content(self) -> str:
        return (self.message.get("content") or "").strip()

    @property
    def tool_calls(self) -> list[dict[str, Any]]:
        return self.message.get("tool_calls") or []


class LLM(Protocol):
    def chat(
        self, messages: list[dict[str, Any]], tools: list[dict[str, Any]], tool_choice: str = "auto"
    ) -> Completion: ...


class OpenAIChat:
    def __init__(self, cfg: Config, retries: int = 3, sleep: Callable[[float], None] = time.sleep) -> None:
        self.cfg = cfg
        self.retries = retries
        self.sleep = sleep

    def chat(
        self, messages: list[dict[str, Any]], tools: list[dict[str, Any]], tool_choice: str = "auto"
    ) -> Completion:
        payload = {
            "model": self.cfg.model,
            "messages": messages,
            "tools": tools,
            "tool_choice": tool_choice,
            "temperature": 0.1,
            "max_tokens": 4096,
        }
        headers = {"Content-Type": "application/json", "Authorization": f"Bearer {self.cfg.api_key}"}
        problem = ""
        for attempt in range(self.retries + 1):
            if attempt:
                self.sleep(2 ** (attempt - 1))
            try:
                resp = requests.post(
                    f"{self.cfg.base_url}/chat/completions",
                    json=payload,
                    headers=headers,
                    timeout=self.cfg.http_timeout,
                )
            except (requests.ConnectionError, requests.Timeout) as e:
                problem = type(e).__name__
                log.warning("LLM request failed (%s), attempt %d", problem, attempt + 1)
                continue
            if resp.status_code in RETRY_STATUS:
                problem = f"HTTP {resp.status_code}"
                log.warning("LLM returned %s, attempt %d", problem, attempt + 1)
                continue
            if not resp.ok:
                raise LLMError(f"HTTP {resp.status_code}: {resp.text[:300]}")
            return _parse(resp)
        raise LLMError(f"giving up after {self.retries + 1} attempts: {problem}")


def _parse(resp: requests.Response) -> Completion:
    try:
        data = resp.json()
        message = data["choices"][0]["message"]
    except (ValueError, KeyError, IndexError, TypeError) as e:
        raise LLMError(f"malformed LLM response: {e!r}") from e
    if not isinstance(message, dict):
        raise LLMError("malformed LLM response: message is not an object")
    return Completion(message=message, usage=data.get("usage") or {})
