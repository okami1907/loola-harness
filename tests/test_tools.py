import time
from pathlib import Path

import pytest

from harness.registry import Registry, parse_skill
from harness.tools.base import ToolError, run_process, safe_path, truncate
from harness.tools.catalog import CATALOG


def test_safe_path_rejects_escape_and_outside_symlink(tmp_path: Path) -> None:
    (tmp_path / "ws").mkdir()
    (tmp_path / "secret").write_text("x")
    (tmp_path / "ws" / "link").symlink_to(tmp_path / "secret")
    ws = tmp_path / "ws"
    assert safe_path(ws, "a/b.txt") == ws.resolve() / "a" / "b.txt"
    for bad in ("../secret", "/etc/passwd", "link"):
        with pytest.raises(ToolError):
            safe_path(ws, bad)


def test_truncate_keeps_head_and_tail() -> None:
    text = "A" * 100 + "B" * 100
    out = truncate(text, 30)
    assert out.startswith("A" * 20) and out.endswith("B" * 10)
    assert "[... 170 characters truncated ...]" in out
    assert truncate("short", 30) == "short"


def test_run_process_timeout_kills_process_group(tmp_path: Path) -> None:
    start = time.monotonic()
    out = run_process(["bash", "-c", "sleep 30 & sleep 30"], tmp_path, timeout=0.5)
    assert out.startswith("Error: command timed out")
    assert time.monotonic() - start < 5


def test_registry_search_and_skill_mark_tools_loaded(tmp_path: Path) -> None:
    reg = Registry(tmp_path)
    found = reg.search_tools("edit a file")
    assert '"name": "edit_file"' in found
    assert "edit_file" in reg.loaded
    skill = reg.load_skill("release-notes")
    assert "changelog_add" in skill and "changelog_add" in reg.loaded
    assert reg.load_skill("release").startswith("Error: unknown skill")


def test_skill_tool_is_gated_until_its_skill_is_loaded(tmp_path: Path) -> None:
    reg = Registry(tmp_path)
    (tmp_path / "pyproject.toml").write_text('[project]\nversion = "1.0.0"\n')
    first = reg.call_tool("bump_version", {"part": "patch"})
    assert first.startswith("Not executed") and "# Release notes" in first
    assert "1.0.0" in (tmp_path / "pyproject.toml").read_text()
    assert reg.call_tool("bump_version", {"part": "patch"}) == "version 1.0.0 -> 1.0.1"
    assert reg.call_tool("read_file", {"path": "pyproject.toml"}).startswith(
        "pyproject.toml"
    )  # core: no gate


def test_call_tool_returns_errors_to_model(tmp_path: Path) -> None:
    reg = Registry(tmp_path)
    reg.loaded_skills.update(reg.skills)
    assert "Closest matches: ['read_file'" in reg.call_tool("read_fil", {})
    invalid = reg.call_tool("read_file", {})
    assert invalid.startswith("Error: invalid arguments for read_file: path") and '"start_line"' in invalid
    assert (
        reg.call_tool("functions.read_file", {"path": "missing.txt"}) == "Error: file not found: missing.txt"
    )
    assert reg.call_tool("read_file", {"path": "missing.txt"}) == "Error: file not found: missing.txt"
    assert "outside the workspace" in reg.call_tool("read_file", {"path": "../x"})


def test_edit_file_requires_unique_match(tmp_path: Path) -> None:
    reg = Registry(tmp_path)
    reg.loaded_skills.update(reg.skills)
    (tmp_path / "f.py").write_text("a = 1\na = 1\n")
    assert "occurs 2 times in f.py (lines [1, 2])" in reg.call_tool(
        "edit_file", {"path": "f.py", "old": "a = 1", "new": "b"}
    )
    assert "not found" in reg.call_tool("edit_file", {"path": "f.py", "old": "zzz", "new": "b"})
    hint = reg.call_tool("edit_file", {"path": "f.py", "old": "    a = 1\n", "new": "b"})
    assert "Closest line 1, copy it exactly (whitespace matters): 'a = 1'" in hint
    broken = reg.call_tool("edit_file", {"path": "f.py", "old": "a = 1\na", "new": "def ("})
    assert broken.startswith("Error: not saved: the result would not parse")
    assert (tmp_path / "f.py").read_text() == "a = 1\na = 1\n"
    assert "would not parse" in reg.call_tool("write_file", {"path": "g.py", "content": "if:"})
    assert reg.call_tool("write_file", {"path": "g.txt", "content": "if:"}).startswith("wrote")
    assert reg.call_tool("edit_file", {"path": "f.py", "old": "a = 1\na", "new": "b"}) == "edited f.py"


def test_release_tools(tmp_path: Path) -> None:
    reg = Registry(tmp_path)
    reg.loaded_skills.update(reg.skills)
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "x"\nversion = "1.2.0"\n')
    (tmp_path / "CHANGELOG.md").write_text("# Changelog\n\n## [1.2.0] - 2026-11-20\n\n- old\n")
    assert reg.call_tool("bump_version", {"part": "patch"}) == "version 1.2.0 -> 1.2.1"
    args = {"version": "1.2.1", "section": "Fixed", "entries": ["`a`: b"], "date": "2026-12-02"}
    reg.call_tool("changelog_add", args)
    text = (tmp_path / "CHANGELOG.md").read_text()
    assert text.index("## [1.2.1]") < text.index("## [1.2.0]")


def test_all_schemas_are_objects_and_skills_reference_real_tools() -> None:
    for tool in CATALOG.values():
        assert tool.schema()["function"]["parameters"]["type"] == "object"
    for skill in Registry(Path(".")).skills.values():
        assert set(skill.tools) <= set(CATALOG), skill.name


def test_parse_skill_front_matter() -> None:
    skill = parse_skill("---\nname: s\ndescription: d\ntools: [a, b]\n---\nBody\n")
    assert (skill.name, skill.tools, skill.body) == ("s", ["a", "b"], "Body")


def test_loaded_schemas_skip_core_tools(tmp_path: Path) -> None:
    reg = Registry(tmp_path)
    reg.load_skill("python-debugging")
    schemas = reg.loaded_schemas()
    assert '"name": "run_pytest"' in schemas and '"name": "read_file"' not in schemas


def test_child_processes_do_not_see_secrets(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_API_KEY", "sk-test-not-a-real-key")
    out = run_process(["bash", "-c", "env"], tmp_path, timeout=10)
    assert "sk-test-not-a-real-key" not in out and "PATH=" in out


def test_load_dotenv_does_not_touch_os_environ(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import os

    from harness.config import load_dotenv

    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.setenv("LLM_MODEL", "from-env")
    (tmp_path / ".env").write_text("LLM_API_KEY=sk-test-dotenv\nLLM_MODEL=from-file\n")
    values = load_dotenv(tmp_path / ".env")
    assert values["LLM_API_KEY"] == "sk-test-dotenv" and values["LLM_MODEL"] == "from-env"
    assert "LLM_API_KEY" not in os.environ


def test_changelog_add_requires_every_changed_module(tmp_path: Path) -> None:
    import subprocess

    git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    (tmp_path / "pkg").mkdir()
    (tmp_path / "tests").mkdir()
    for f in ("pkg/alpha.py", "pkg/beta.py", "tests/test_alpha.py"):
        (tmp_path / f).write_text("x = 1\n")
    (tmp_path / "CHANGELOG.md").write_text("# Changelog\n\n## [1.0.0] - 2026-01-01\n\n- old\n")
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run([*git, "add", "-A"], cwd=tmp_path, check=True)
    subprocess.run([*git, "commit", "-qm", "init"], cwd=tmp_path, check=True)
    (tmp_path / "pkg/alpha.py").write_text("x = 2\n")
    (tmp_path / "pkg/beta.py").write_text("x = 3\n")
    subprocess.run(
        [*git, "commit", "-qam", "fix beta"], cwd=tmp_path, check=True
    )  # committed changes count too
    (tmp_path / "tests/test_alpha.py").write_text("x = 4\n")  # tests need no entry
    reg = Registry(tmp_path)
    reg.loaded_skills.update(reg.skills)
    args = {"version": "1.0.1", "section": "Fixed", "date": "2026-12-02", "entries": ["`alpha`: fixed"]}
    before = (tmp_path / "CHANGELOG.md").read_text()
    refused = reg.call_tool("changelog_add", args)
    assert refused.startswith("Error: not written") and "['beta']" in refused
    assert (tmp_path / "CHANGELOG.md").read_text() == before
    ok = reg.call_tool("changelog_add", {**args, "entries": ["`pkg.alpha`: fixed", "`beta`: fixed"]})
    assert ok == "added 1.0.1 section to CHANGELOG.md"
