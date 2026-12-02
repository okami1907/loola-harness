"""Tool primitives: definition, workspace path safety, process execution, output truncation."""

from __future__ import annotations

import os
import signal
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import BaseModel


class ToolError(Exception):
    """An error the model should see and can fix (bad path, missing file, failed edit)."""


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    args: type[BaseModel]
    func: Callable[[Path, Any], str]

    def schema(self) -> dict[str, Any]:
        params = self.args.model_json_schema()
        params.pop("title", None)
        for prop in params.get("properties", {}).values():
            prop.pop("title", None)
        return {
            "type": "function",
            "function": {"name": self.name, "description": self.description, "parameters": params},
        }


def safe_path(workdir: Path, path: str) -> Path:
    """Resolve `path` inside `workdir`; symlinks pointing outside are rejected."""
    root = workdir.resolve()
    target = (root / path).resolve()
    if not target.is_relative_to(root):
        raise ToolError(f"path '{path}' is outside the workspace")
    return target


def truncate(text: str, limit: int) -> str:
    """Keep head and tail; the marker tells the model how much was cut."""
    if len(text) <= limit:
        return text
    head = limit * 2 // 3
    tail = limit - head
    cut = len(text) - head - tail
    return f"{text[:head]}\n[... {cut} characters truncated ...]\n{text[-tail:]}"


# Only these variables reach the agent's processes: no API keys or other secrets of the harness.
SAFE_ENV = ("PATH", "HOME", "LANG", "LC_ALL", "TERM", "TMPDIR", "USER")


def child_env() -> dict[str, str]:
    return {k: v for k, v in os.environ.items() if k in SAFE_ENV}


def run_process(argv: list[str], cwd: Path, timeout: float, stdin: str | None = None) -> str:
    """Run without a shell in its own process group; on timeout SIGTERM, then SIGKILL the group."""
    proc = subprocess.Popen(
        argv,
        cwd=cwd,
        env=child_env(),
        stdin=subprocess.PIPE if stdin is not None else subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",  # binary output must not crash the run
        start_new_session=True,
    )
    try:
        out, _ = proc.communicate(stdin, timeout=timeout)
    except subprocess.TimeoutExpired:
        _kill_group(proc)
        out, _ = proc.communicate()
        return f"Error: command timed out after {timeout:.0f}s\n{out or ''}"
    return f"Exit code: {proc.returncode}\n{out}"


def _kill_group(proc: subprocess.Popen[str]) -> None:
    pgid = os.getpgid(proc.pid)
    os.killpg(pgid, signal.SIGTERM)
    try:
        proc.wait(timeout=2)
    except subprocess.TimeoutExpired:
        os.killpg(pgid, signal.SIGKILL)
