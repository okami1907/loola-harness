"""Deterministic verdict for the benchmark task: original tests pass, version bumped, CHANGELOG written."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

NEW_VERSION = "1.2.1"


def check(workdir: Path, fixture: Path) -> dict[str, bool]:
    # The agent may have edited tests; the verdict uses the original ones.
    shutil.rmtree(workdir / "tests", ignore_errors=True)
    shutil.copytree(fixture / "tests", workdir / "tests")
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"],
            cwd=workdir,
            capture_output=True,
            timeout=120,
        )
        tests_pass = proc.returncode == 0
    except subprocess.TimeoutExpired:
        tests_pass = False

    try:
        version = tomllib.loads((workdir / "pyproject.toml").read_text())["project"]["version"]
    except (OSError, tomllib.TOMLDecodeError, KeyError):
        version = None

    changelog = (workdir / "CHANGELOG.md").read_text() if (workdir / "CHANGELOG.md").exists() else ""
    old = (fixture / "CHANGELOG.md").read_text()
    old_section = old[old.index("## [1.2.0]") :].strip()
    m = re.search(
        rf"^## \[{re.escape(NEW_VERSION)}\] - \d{{4}}-\d{{2}}-\d{{2}}\n(.*?)(?=^## \[)",
        changelog,
        re.M | re.S,
    )
    section = m.group(1) if m else ""
    # Every module with a test file has exactly one bug, so every one must appear in the changelog.
    modules = [p.stem.removeprefix("test_") for p in (fixture / "tests").glob("test_*.py")]
    return {
        "tests_pass": tests_pass,
        "version_bumped": version == NEW_VERSION,
        "changelog_section": bool(m) and "### Fixed" in section,
        # `parser` and `inventory.parser` both name the module.
        "changelog_modules": all(re.search(rf"`(?:\w+\.)*{mod}`", section) for mod in modules),
        "old_section_intact": old_section in changelog,
    }
