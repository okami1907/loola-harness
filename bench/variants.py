"""The two variants under test, run the same way: task + workdir in, status out."""

from __future__ import annotations

import contextlib
import importlib
import io
import json
import os
from pathlib import Path
from typing import Any

from harness.config import Config
from harness.registry import Registry, execute, load_skills
from harness.tools.base import Tool, truncate
from harness.tools.catalog import CATALOG

SKILLS_PROMPT = "\n\nBesides `bash` you have all catalog tools listed in `tools`.\n\n# Skills\n\n"


def run_baseline(
    task: str, workdir: Path, cfg: Config, log: io.TextIOBase, extra_tools: dict[str, Tool] | None = None
) -> dict[str, Any]:
    """The original loop untouched; only module attributes are replaced.

    Replaced: config, tool catalog, skills in the system prompt, MAX_TURNS, and the same tool-output limit
    as the new harness, so token differences come from tool loading and compaction, not from truncation.
    """
    import baseline.agent as b

    b = importlib.reload(b)
    b.LLM_BASE_URL, b.LLM_MODEL = cfg.base_url, cfg.model
    b.LLM_HEADERS = {"Content-Type": "application/json", "Authorization": f"Bearer {cfg.api_key}"}
    b.MAX_TURNS = cfg.max_turns
    catalog = {**CATALOG, **(extra_tools or {})}
    b.LLM_TOOLS = b.LLM_TOOLS + [t.schema() for t in catalog.values()]
    skills = "\n\n".join(f"## {s.name}\n{s.description}\n\n{s.body}" for s in load_skills().values())
    b.SYSTEM_PROMPT = b.SYSTEM_PROMPT + SKILLS_PROMPT + skills
    original_call_tool = b.call_tool

    def call_tool(name: str, arguments: dict[str, Any]) -> str:
        if name in catalog:
            output = execute(catalog[name], workdir, arguments)
        else:
            output = original_call_tool(name, arguments)
        return truncate(output, cfg.tool_output_limit)

    b.call_tool = call_tool
    cwd = os.getcwd()
    out = io.StringIO()
    try:
        os.chdir(workdir)  # the original bash tool runs in the process cwd
        with contextlib.redirect_stdout(out):
            b.agent_loop(task)
    except json.JSONDecodeError as e:
        return {"status": "crash_bad_tool_json", "error": str(e)}
    finally:
        os.chdir(cwd)
        log.write(out.getvalue())
    finished = "Agent finished" in out.getvalue()
    return {"status": "done" if finished else "max_turns"}


def run_harness(
    task: str, workdir: Path, cfg: Config, log: io.TextIOBase, extra_tools: dict[str, Tool] | None = None
) -> dict[str, Any]:
    from harness.agent import Agent
    from harness.llm import OpenAIChat

    registry = Registry(workdir, catalog={**CATALOG, **(extra_tools or {})})
    result = Agent(cfg, OpenAIChat(cfg), workdir, registry).run(task)
    log.write(json.dumps(result.journal, indent=1, ensure_ascii=False))  # append-only, survives compaction
    return {"status": result.status, "compactions": result.compactions}


VARIANTS = {"baseline": run_baseline, "harness": run_harness}
