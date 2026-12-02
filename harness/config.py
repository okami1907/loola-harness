"""Configuration from environment variables. Secrets are never logged."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path


class ConfigError(ValueError):
    pass


@dataclass(frozen=True)
class Config:
    base_url: str
    api_key: str
    model: str
    context_window: int = 16384
    max_turns: int = 60
    max_total_tokens: int = 2_000_000
    tool_output_limit: int = 8000  # characters kept per tool result
    http_timeout: float = 120.0
    compact_threshold: float = 0.75
    compact_target: float = 0.40
    command_timeout: float = 120.0  # same as the original bash tool

    def __repr__(self) -> str:  # keep the key out of logs and tracebacks
        return f"Config(base_url={self.base_url!r}, model={self.model!r}, window={self.context_window})"

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> Config:
        env = os.environ if env is None else env
        missing = [k for k in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL") if not env.get(k)]
        if missing:
            raise ConfigError(f"missing environment variables: {', '.join(missing)}")
        try:
            return cls(
                base_url=env["LLM_BASE_URL"].rstrip("/"),
                api_key=env["LLM_API_KEY"],
                model=env["LLM_MODEL"],
                context_window=int(env.get("CONTEXT_WINDOW", cls.context_window)),
                max_turns=int(env.get("MAX_TURNS", cls.max_turns)),
                max_total_tokens=int(env.get("MAX_TOTAL_TOKENS", cls.max_total_tokens)),
                tool_output_limit=int(env.get("TOOL_OUTPUT_LIMIT", cls.tool_output_limit)),
                http_timeout=float(env.get("LLM_TIMEOUT", cls.http_timeout)),
            )
        except ValueError as e:
            raise ConfigError(f"invalid numeric setting: {e}") from e


def load_dotenv(path: Path = Path(".env")) -> dict[str, str]:
    """Settings from `.env` merged under the process environment (which wins).

    The values are returned, not written into `os.environ`, so child processes (the agent's bash) never
    inherit the API key from `.env`.
    """
    values: dict[str, str] = {}
    if path.is_file():
        for line in path.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip().strip("'\"")
    return {**values, **os.environ}
