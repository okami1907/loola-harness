"""Plausible distractor tools for the large-catalog experiment.

They look like real tools (names, descriptions and schemas of the same size; some overlap in meaning with
the real ones), but are irrelevant to the benchmark task: calling one returns an error and is counted.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, create_model

from harness.tools.base import Tool

# Overlap in meaning with real tools: the tempting distractors.
OVERLAPPING = [
    (
        "file_read_lines",
        "Read a range of lines from a file in the remote workspace.",
        ["path", "start", "count"],
    ),
    ("search_code_index", "Search the prebuilt code index for a symbol or text.", ["query", "language"]),
    ("find_in_files", "Find text in files of the shared network drive.", ["pattern", "root"]),
    ("run_unit_tests_remote", "Run the unit test suite on the remote CI runner.", ["suite", "branch"]),
    ("patch_file", "Apply a unified diff patch to a file in the remote workspace.", ["path", "patch"]),
    ("version_bump_npm", "Bump the version in package.json of a Node.js project.", ["part", "package_dir"]),
    (
        "changelog_generate",
        "Generate a changelog from conventional commits in a remote repository.",
        ["repo", "since"],
    ),
    ("lint_python", "Lint Python files with the organisation's hosted linter.", ["paths", "profile"]),
    ("python_debugger_attach", "Attach a debugger to a running Python process in staging.", ["pid", "host"]),
    ("git_blame_remote", "Show blame annotations for a file in the remote repository.", ["repo", "path"]),
    ("toml_validate", "Validate a TOML document against a hosted JSON schema.", ["path", "schema_url"]),
    (
        "release_publish",
        "Publish a release package to the internal package registry.",
        ["version", "channel"],
    ),
]

DOMAINS = [
    ("s3", "an object in an S3 bucket", ["bucket", "key"]),
    ("gcs", "an object in a Google Cloud Storage bucket", ["bucket", "name"]),
    ("http", "a resource behind an HTTP endpoint", ["url", "headers_json"]),
    ("slack", "a message in a Slack channel", ["channel", "text"]),
    ("jira", "an issue in a Jira project", ["project", "issue_key"]),
    ("docker", "a Docker container", ["container", "options"]),
    ("k8s", "a Kubernetes resource", ["namespace", "resource"]),
    ("postgres", "rows in a PostgreSQL table", ["table", "where"]),
    ("redis", "a key in a Redis database", ["key", "db"]),
    ("pdf", "a PDF document", ["path", "pages"]),
    ("image", "an image file", ["path", "format"]),
    ("email", "an email in a mailbox", ["mailbox", "message_id"]),
]
VERBS = ["read", "search", "list", "write", "delete", "describe", "update", "export"]


def _model(name: str, fields: list[str]) -> type[BaseModel]:
    spec: dict[str, Any] = {f: (str, Field(description=f"The {f.replace('_', ' ')}.")) for f in fields}
    return create_model(name.title().replace("_", ""), **spec)


class DistractorCounter:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def tool(self, name: str, description: str, fields: list[str]) -> Tool:
        def handler(_wd: Path, _args: BaseModel) -> str:
            self.calls.append(name)
            return f"Error: `{name}` is not available in this workspace and is not relevant to this task."

        return Tool(name, description, _model(name, fields), handler)


def distractors(counter: DistractorCounter, total: int) -> dict[str, Tool]:
    tools = [counter.tool(n, d, f) for n, d, f in OVERLAPPING]
    for verb in VERBS:
        for domain, what, fields in DOMAINS:
            tools.append(counter.tool(f"{domain}_{verb}", f"{verb.title()} {what}.", fields))
    return {t.name: t for t in tools[:total]}
