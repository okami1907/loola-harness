"""Skills and tool catalog behind a small, fixed set of meta-tools.

The `tools` array sent to the LLM never changes during a session. Schemas of catalog tools reach the
model as *tool results* (search_tools / load_skill), so the cached prompt prefix stays intact.
"""

from __future__ import annotations

import difflib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from harness.tools.base import Tool, ToolError
from harness.tools.catalog import CATALOG

SKILLS_DIR = Path(__file__).parent / "skills"
SEARCH_LIMIT = 5
# Always-on catalog tools: the ones nearly every coding task needs. Hiding them made the model fall back
# to ad-hoc bash (see README, "Decisions"). The long tail stays behind search_tools / load_skill.
CORE_TOOLS = ("read_file", "edit_file", "grep")


@dataclass(frozen=True)
class Skill:
    name: str
    description: str
    tools: list[str]
    body: str
    final: str = ""  # the tool whose success completes the skill's procedure


def parse_skill(text: str) -> Skill:
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
    if not m:
        raise ValueError("SKILL.md must start with a --- front matter block")
    meta: dict[str, str] = {}
    for line in m.group(1).splitlines():
        key, _, value = line.partition(":")
        meta[key.strip()] = value.strip()
    tools = [t.strip() for t in meta.get("tools", "").strip("[]").split(",") if t.strip()]
    return Skill(meta["name"], meta["description"], tools, m.group(2).strip(), meta.get("final", ""))


def load_skills(directory: Path = SKILLS_DIR) -> dict[str, Skill]:
    skills = [parse_skill(p.read_text()) for p in sorted(directory.glob("*/SKILL.md"))]
    return {s.name: s for s in skills}


def _fn(name: str, description: str, props: dict[str, Any], required: list[str]) -> dict[str, Any]:
    params = {"type": "object", "properties": props, "required": required}
    return {"type": "function", "function": {"name": name, "description": description, "parameters": params}}


META_TOOLS: list[dict[str, Any]] = [
    _fn(
        "bash",
        "Execute a bash command in the workspace and return exit code and output.",
        {"command": {"type": "string"}},
        ["command"],
    ),
    _fn(
        "search_tools",
        "Search the tool catalog by keywords; returns matching tools with their JSON schemas.",
        {"query": {"type": "string", "description": "Keywords, e.g. 'edit file' or 'git commit'."}},
        ["query"],
    ),
    _fn(
        "load_skill",
        "Load a skill: its instructions and the schemas of its tools.",
        {"name": {"type": "string"}},
        ["name"],
    ),
    _fn(
        "call_tool",
        "Call a catalog tool by name. Arguments must match the schema returned by search_tools/load_skill.",
        {"name": {"type": "string"}, "arguments": {"type": "object"}},
        ["name", "arguments"],
    ),
]


def normalize_name(name: str) -> str:
    """Models sometimes prefix tool names with their namespace, e.g. `functions.read_file`."""
    return name.removeprefix("functions.").strip()


def session_tools() -> list[dict[str, Any]]:
    """The fixed `tools` array for a whole session: meta-tools plus core catalog tools."""
    return META_TOOLS + [CATALOG[name].schema() for name in CORE_TOOLS]


def skills_index(skills: dict[str, Skill]) -> str:
    return "\n".join(f"- {s.name}: {s.description} (tools: {', '.join(s.tools)})" for s in skills.values())


def execute(tool: Tool, workdir: Path, arguments: dict[str, Any]) -> str:
    """Validate arguments against the tool's model and run it; model-fixable errors come back as text."""
    try:
        args = tool.args.model_validate(arguments)
    except ValidationError as e:
        problems = "; ".join(f"{'.'.join(map(str, x['loc'])) or '(root)'}: {x['msg']}" for x in e.errors())
        schema = json.dumps(tool.schema()["function"]["parameters"])
        return f"Error: invalid arguments for {tool.name}: {problems}. Expected schema: {schema}"
    try:
        return tool.func(workdir, args)
    except ToolError as e:
        return f"Error: {e}"
    except OSError as e:
        return f"Error: {type(e).__name__}: {e}"


@dataclass
class Registry:
    workdir: Path
    catalog: dict[str, Tool] = field(default_factory=lambda: dict(CATALOG))
    skills: dict[str, Skill] = field(default_factory=load_skills)
    loaded: list[str] = field(default_factory=list)  # catalog tools whose schemas the model has seen
    loaded_skills: set[str] = field(default_factory=set)
    completed_skills: set[str] = field(default_factory=set)

    def _mark_loaded(self, names: list[str]) -> None:
        self.loaded.extend(n for n in names if n not in self.loaded)

    def _schemas(self, names: list[str]) -> str:
        return "\n".join(json.dumps(self.catalog[n].schema()["function"]) for n in names)

    def search_tools(self, query: str) -> str:
        words = [w for w in re.findall(r"[a-z0-9]+", query.lower()) if len(w) > 1]
        scored = []
        for tool in self.catalog.values():
            owners = " ".join(s.name for s in self.skills.values() if tool.name in s.tools)
            haystack = f"{tool.name.replace('_', ' ')} {tool.description} {owners}".lower()
            score = sum(haystack.count(w) for w in words)
            if score:
                scored.append((-score, tool.name))
        names = [n for _, n in sorted(scored)[:SEARCH_LIMIT]]
        if not names:
            return "No tools matched. Try other keywords or load a skill."
        self._mark_loaded(names)
        return "Matching tools (call them with call_tool):\n" + self._schemas(names)

    def load_skill(self, name: str) -> str:
        skill = self.skills.get(name)
        if skill is None:
            hint = difflib.get_close_matches(name, list(self.skills), n=3)
            return f"Error: unknown skill '{name}'. Available: {', '.join(self.skills)}. Closest: {hint}"
        self._mark_loaded(skill.tools)
        self.loaded_skills.add(name)
        return (
            f"{skill.body}\n\nTools of this skill (call them with call_tool):\n{self._schemas(skill.tools)}"
        )

    def call_tool(self, name: str, arguments: dict[str, Any]) -> str:
        tool = self.catalog.get(normalize_name(name))
        if tool is None:
            hint = difflib.get_close_matches(name, list(self.catalog), n=3)
            return f"Error: unknown tool '{name}'. Closest matches: {hint}. Use search_tools to find tools."
        gate = self._skill_gate(tool.name)
        if gate:
            return gate
        output = execute(tool, self.workdir, arguments)
        if not output.startswith("Error"):
            self.completed_skills.update(s.name for s in self.skills.values() if s.final == tool.name)
        return output

    def unfinished_procedures(self, budget_tokens: int) -> list[str]:
        """Loaded skills whose final tool has not succeeded yet, if their text fits the budget."""
        names = sorted(
            n for n in self.loaded_skills if self.skills[n].final and n not in self.completed_skills
        )
        size = sum(len(self.skills[n].body) for n in names) // 4
        return names if size <= budget_tokens else []

    def _skill_gate(self, name: str) -> str:
        """A skill's tools run only after its procedure is in context; otherwise load it and ask to retry."""
        if name in CORE_TOOLS:
            return ""
        owners = [s.name for s in self.skills.values() if name in s.tools]
        if not owners or self.loaded_skills.intersection(owners):
            return ""
        return (
            f"Not executed: `{name}` belongs to skill `{owners[0]}`, which was not loaded. It is loaded now; "
            f"follow its procedure and repeat the call.\n\n{self.load_skill(owners[0])}"
        )

    def loaded_schemas(self) -> str:
        """Schemas to re-inject after compaction; core tools are already in the fixed `tools` array."""
        return self._schemas([n for n in self.loaded if n not in CORE_TOOLS])
