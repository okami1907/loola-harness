"""The tool catalog: ~25 workspace tools. Schemas are generated from the Pydantic argument models."""

from __future__ import annotations

import csv
import datetime as dt
import difflib
import fnmatch
import json
import re
import sqlite3
import statistics
import sys
import tomllib
from pathlib import Path

from pydantic import BaseModel, Field

from harness.tools.base import Tool, ToolError, run_process, safe_path

TIMEOUT = 120.0


def _read(path: Path) -> str:
    if not path.is_file():
        raise ToolError(f"file not found: {path.name}")
    return path.read_text(errors="replace")


def _rel(workdir: Path, path: Path) -> str:
    return str(path.relative_to(workdir.resolve()))


# --- files -----------------------------------------------------------------


class ReadFile(BaseModel):
    path: str
    start_line: int = Field(1, ge=1, description="First line to show (1-based).")
    max_lines: int = Field(400, ge=1, le=2000)


def read_file(wd: Path, a: ReadFile) -> str:
    lines = _read(safe_path(wd, a.path)).splitlines()
    chunk = lines[a.start_line - 1 : a.start_line - 1 + a.max_lines]
    body = "\n".join(f"{i:5d}  {line}" for i, line in enumerate(chunk, a.start_line))
    return f"{a.path} ({len(lines)} lines)\n{body}"


class WriteFile(BaseModel):
    path: str
    content: str


def _check_python(path: Path, text: str) -> None:
    """Refuse to save a .py file that does not parse; the model gets the exact error instead."""
    if path.suffix != ".py":
        return
    try:
        compile(text, str(path.name), "exec")
    except SyntaxError as e:
        raise ToolError(f"not saved: the result would not parse ({e.msg} at line {e.lineno})") from e


def write_file(wd: Path, a: WriteFile) -> str:
    p = safe_path(wd, a.path)
    _check_python(p, a.content)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(a.content)
    return f"wrote {len(a.content)} characters to {a.path}"


class EditFile(BaseModel):
    path: str
    old: str = Field(description="Exact text to replace; must occur exactly once.")
    new: str


def edit_file(wd: Path, a: EditFile) -> str:
    p = safe_path(wd, a.path)
    text = _read(p)
    n = text.count(a.old)
    if n == 0:
        raise ToolError(f"'old' text not found in {a.path}.{_closest_line(text, a.old)}")
    if n > 1:
        lines = [text.count("\n", 0, m.start()) + 1 for m in re.finditer(re.escape(a.old), text)]
        raise ToolError(
            f"'old' text occurs {n} times in {a.path} (lines {lines}); "
            "include surrounding lines to make it unique"
        )
    new_text = text.replace(a.old, a.new)
    _check_python(p, new_text)
    p.write_text(new_text)
    return f"edited {a.path}"


def _closest_line(text: str, old: str) -> str:
    """Point at the most similar line, so whitespace or typo mismatches are fixed in one step."""
    first = next((line for line in old.splitlines() if line.strip()), "")
    lines = text.splitlines()
    match = difflib.get_close_matches(first, lines, n=1, cutoff=0.6)
    if not match:
        return " Re-read the file and copy the text exactly."
    number = lines.index(match[0]) + 1
    return f" Closest line {number}, copy it exactly (whitespace matters): {match[0]!r}"


class AppendFile(BaseModel):
    path: str
    content: str


def append_file(wd: Path, a: AppendFile) -> str:
    p = safe_path(wd, a.path)
    with p.open("a") as f:
        f.write(a.content)
    return f"appended {len(a.content)} characters to {a.path}"


class ListDir(BaseModel):
    path: str = "."
    recursive: bool = False


def list_dir(wd: Path, a: ListDir) -> str:
    root = safe_path(wd, a.path)
    if not root.is_dir():
        raise ToolError(f"not a directory: {a.path}")
    items = root.rglob("*") if a.recursive else root.iterdir()
    names = sorted(
        _rel(wd, p) + ("/" if p.is_dir() else "")
        for p in items
        if not any(part.startswith(".") or part == "__pycache__" for part in p.relative_to(root).parts)
    )
    return "\n".join(names[:500]) or "(empty)"


class GlobFiles(BaseModel):
    pattern: str = Field(description="Glob relative to the workspace, e.g. 'src/**/*.py'.")


def glob_files(wd: Path, a: GlobFiles) -> str:
    root = wd.resolve()
    hits = sorted(_rel(wd, p) for p in root.glob(a.pattern) if p.is_file())
    return "\n".join(hits[:500]) or "(no matches)"


class Grep(BaseModel):
    pattern: str = Field(description="Python regular expression.")
    path: str = "."
    include: str = Field("*", description="Filename glob filter, e.g. '*.py'.")


def grep(wd: Path, a: Grep) -> str:
    try:
        rx = re.compile(a.pattern)
    except re.error as e:
        raise ToolError(f"invalid regex: {e}") from e
    root = safe_path(wd, a.path)
    files = [root] if root.is_file() else sorted(p for p in root.rglob("*") if p.is_file())
    out: list[str] = []
    for p in files:
        if not fnmatch.fnmatch(p.name, a.include) or "__pycache__" in p.parts:
            continue
        for i, line in enumerate(p.read_text(errors="replace").splitlines(), 1):
            if rx.search(line):
                out.append(f"{_rel(wd, p)}:{i}: {line}")
                if len(out) >= 200:
                    return "\n".join(out) + "\n[stopped at 200 matches]"
    return "\n".join(out) or "(no matches)"


class PathArg(BaseModel):
    path: str


def file_info(wd: Path, a: PathArg) -> str:
    p = safe_path(wd, a.path)
    if not p.exists():
        raise ToolError(f"not found: {a.path}")
    st = p.stat()
    lines = len(p.read_text(errors="replace").splitlines()) if p.is_file() else 0
    mtime = dt.datetime.fromtimestamp(st.st_mtime).isoformat(timespec="seconds")
    return f"{a.path}: {'dir' if p.is_dir() else 'file'}, {st.st_size} bytes, {lines} lines, modified {mtime}"


def delete_file(wd: Path, a: PathArg) -> str:
    p = safe_path(wd, a.path)
    if not p.is_file():
        raise ToolError(f"file not found: {a.path}")
    p.unlink()
    return f"deleted {a.path}"


class MoveFile(BaseModel):
    src: str
    dst: str


def move_file(wd: Path, a: MoveFile) -> str:
    s, d = safe_path(wd, a.src), safe_path(wd, a.dst)
    if not s.exists():
        raise ToolError(f"not found: {a.src}")
    d.parent.mkdir(parents=True, exist_ok=True)
    s.rename(d)
    return f"moved {a.src} -> {a.dst}"


def make_dir(wd: Path, a: PathArg) -> str:
    safe_path(wd, a.path).mkdir(parents=True, exist_ok=True)
    return f"created {a.path}"


class DiffFiles(BaseModel):
    a: str
    b: str


def diff_files(wd: Path, a: DiffFiles) -> str:
    left = _read(safe_path(wd, a.a)).splitlines(keepends=True)
    right = _read(safe_path(wd, a.b)).splitlines(keepends=True)
    return "".join(difflib.unified_diff(left, right, a.a, a.b)) or "(identical)"


class ReplaceRegex(BaseModel):
    path: str
    pattern: str
    replacement: str
    max_count: int = Field(0, ge=0, description="0 = replace all occurrences.")


def replace_regex(wd: Path, a: ReplaceRegex) -> str:
    p = safe_path(wd, a.path)
    try:
        text, n = re.subn(a.pattern, a.replacement, _read(p), count=a.max_count)
    except re.error as e:
        raise ToolError(f"invalid regex: {e}") from e
    p.write_text(text)
    return f"{n} replacement(s) in {a.path}"


class CountLines(BaseModel):
    pattern: str = Field("**/*.py", description="Glob of files to count.")


def count_lines(wd: Path, a: CountLines) -> str:
    total = 0
    rows = []
    for p in sorted(wd.resolve().glob(a.pattern)):
        if p.is_file():
            n = len(p.read_text(errors="replace").splitlines())
            total += n
            rows.append(f"{n:6d}  {_rel(wd, p)}")
    return "\n".join(rows + [f"{total:6d}  total"])


# --- execution ---------------------------------------------------------------


class RunPytest(BaseModel):
    args: list[str] = Field(
        default_factory=list, description="Extra pytest arguments, e.g. ['-x', 'tests/']."
    )


def run_pytest(wd: Path, a: RunPytest) -> str:
    return run_process([sys.executable, "-m", "pytest", "-q", *a.args], wd, TIMEOUT)


class RunPython(BaseModel):
    code: str = Field(description="Python source, executed with the workspace as cwd.")


def run_python(wd: Path, a: RunPython) -> str:
    return run_process([sys.executable, "-c", a.code], wd, TIMEOUT)


# --- git ---------------------------------------------------------------------


class NoArgs(BaseModel):
    pass


def git_status(wd: Path, a: NoArgs) -> str:
    return run_process(["git", "status", "--short"], wd, TIMEOUT)


class GitDiff(BaseModel):
    path: str | None = None


def git_diff(wd: Path, a: GitDiff) -> str:
    extra = ["--", str(safe_path(wd, a.path))] if a.path else []
    return run_process(["git", "diff", *extra], wd, TIMEOUT)


class GitLog(BaseModel):
    n: int = Field(10, ge=1, le=100)


def git_log(wd: Path, a: GitLog) -> str:
    return run_process(["git", "log", "--oneline", f"-{a.n}"], wd, TIMEOUT)


class GitCommit(BaseModel):
    message: str


def git_commit(wd: Path, a: GitCommit) -> str:
    add = run_process(["git", "add", "-A"], wd, TIMEOUT)
    if not add.startswith("Exit code: 0"):
        return add
    return run_process(["git", "commit", "-q", "-m", a.message], wd, TIMEOUT)


# --- data files ----------------------------------------------------------------


class JsonGet(BaseModel):
    path: str
    key_path: str = Field("", description="Dotted path, e.g. 'a.b.0'; empty for the whole document.")


def _walk(doc: object, key_path: str) -> object:
    for key in filter(None, key_path.split(".")):
        if isinstance(doc, list) and key.isdigit() and int(key) < len(doc):
            doc = doc[int(key)]
        elif isinstance(doc, dict) and key in doc:
            doc = doc[key]
        else:
            raise ToolError(f"key '{key}' not found")
    return doc


def _load_json(p: Path) -> object:
    try:
        return json.loads(_read(p))
    except json.JSONDecodeError as e:
        raise ToolError(f"invalid JSON: {e}") from e


def json_get(wd: Path, a: JsonGet) -> str:
    return json.dumps(_walk(_load_json(safe_path(wd, a.path)), a.key_path), indent=2)


class JsonSet(BaseModel):
    path: str
    key_path: str = Field(description="Dotted path of an object key to set, e.g. 'build.version'.")
    value_json: str = Field(description="New value as JSON text, e.g. '\"1.0\"' or '42'.")


def json_set(wd: Path, a: JsonSet) -> str:
    p = safe_path(wd, a.path)
    doc = _load_json(p)
    *parents, last = a.key_path.split(".")
    target = _walk(doc, ".".join(parents))
    if not isinstance(target, dict):
        raise ToolError("parent of key_path is not an object")
    try:
        target[last] = json.loads(a.value_json)
    except json.JSONDecodeError as e:
        raise ToolError(f"value_json is not valid JSON: {e}") from e
    p.write_text(json.dumps(doc, indent=2) + "\n")
    return f"set {a.key_path} in {a.path}"


def csv_summary(wd: Path, a: PathArg) -> str:
    with safe_path(wd, a.path).open(newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        return "(no rows)"
    lines = [f"{len(rows)} rows"]
    for col in rows[0]:
        values = [r[col] for r in rows]
        try:
            nums = [float(v) for v in values]
            lines.append(f"{col}: min={min(nums)} max={max(nums)} mean={statistics.fmean(nums):.3f}")
        except ValueError:
            lines.append(f"{col}: {len(set(values))} distinct, e.g. {values[0]!r}")
    return "\n".join(lines)


class SqliteQuery(BaseModel):
    db: str
    sql: str = Field(description="A read-only SELECT statement.")


def sqlite_query(wd: Path, a: SqliteQuery) -> str:
    uri = f"file:{safe_path(wd, a.db)}?mode=ro"
    try:
        with sqlite3.connect(uri, uri=True) as conn:
            cur = conn.execute(a.sql)
            cols = [d[0] for d in cur.description or []]
            rows = cur.fetchmany(200)
    except sqlite3.Error as e:
        raise ToolError(f"sqlite error: {e}") from e
    return "\n".join(["\t".join(cols), *("\t".join(map(str, r)) for r in rows)])


class TomlGet(BaseModel):
    path: str = "pyproject.toml"
    key_path: str = Field("", description="Dotted path, e.g. 'project.version'.")


def toml_get(wd: Path, a: TomlGet) -> str:
    try:
        doc = tomllib.loads(_read(safe_path(wd, a.path)))
    except tomllib.TOMLDecodeError as e:
        raise ToolError(f"invalid TOML: {e}") from e
    return json.dumps(_walk(doc, a.key_path), indent=2)


# --- release ---------------------------------------------------------------------

_VERSION_RE = re.compile(r'^(version\s*=\s*")(\d+)\.(\d+)\.(\d+)(")', re.M)


class BumpVersion(BaseModel):
    part: str = Field(pattern="^(major|minor|patch)$")
    path: str = "pyproject.toml"


def bump_version(wd: Path, a: BumpVersion) -> str:
    p = safe_path(wd, a.path)
    text = _read(p)
    m = _VERSION_RE.search(text)
    if not m:
        raise ToolError(f'no `version = "X.Y.Z"` line in {a.path}')
    major, minor, patch = (int(x) for x in m.group(2, 3, 4))
    new = {
        "major": (major + 1, 0, 0),
        "minor": (major, minor + 1, 0),
        "patch": (major, minor, patch + 1),
    }[a.part]
    version = ".".join(map(str, new))
    p.write_text(text[: m.start()] + f"{m.group(1)}{version}{m.group(5)}" + text[m.end() :])
    return f"version {m.group(2)}.{m.group(3)}.{m.group(4)} -> {version}"


class ChangelogAdd(BaseModel):
    version: str = Field(pattern=r"^\d+\.\d+\.\d+$")
    section: str = Field(pattern="^(Added|Changed|Fixed|Removed)$")
    entries: list[str] = Field(min_length=1)
    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    path: str = "CHANGELOG.md"


def _git_lines(wd: Path, *args: str) -> list[str] | None:
    out = run_process(["git", *args], wd, TIMEOUT)
    if not out.startswith("Exit code: 0\n"):
        return None
    return [line for line in out.split("\n", 1)[1].splitlines() if line.strip()]


def changed_modules(wd: Path, changelog: str) -> list[str]:
    """Python modules changed since the changelog was last committed (committed, unstaged and new files).

    Tests are excluded: they need no changelog entry. Outside a git repository nothing is enforced.
    """
    base = _git_lines(wd, "log", "-1", "--format=%H", "--", changelog)
    if not base:
        return []
    changed = (_git_lines(wd, "diff", "--name-only", base[0]) or []) + (
        _git_lines(wd, "ls-files", "--others", "--exclude-standard") or []
    )
    modules = {
        Path(f).stem
        for f in changed
        if f.endswith(".py")
        and Path(f).name != "__init__.py"
        and not Path(f).name.startswith("test_")
        and "tests" not in Path(f).parts
    }
    return sorted(modules)


def changelog_add(wd: Path, a: ChangelogAdd) -> str:
    p = safe_path(wd, a.path)
    # The rule lives in the tool, not in prose: every changed module needs an entry.
    entries = " ".join(a.entries)
    missing = [m for m in changed_modules(wd, a.path) if not re.search(rf"\b{re.escape(m)}\b", entries)]
    if missing:
        raise ToolError(
            f"not written: no entry mentions changed module(s) {missing}. Add one entry per fixed bug for "
            f'every changed module, e.g. "`{missing[0]}`: <what was fixed>".'
        )
    text = _read(p) if p.exists() else "# Changelog\n"
    block = f"## [{a.version}] - {a.date}\n\n### {a.section}\n\n" + "".join(f"- {e}\n" for e in a.entries)
    m = re.search(r"^## \[", text, re.M)
    text = text[: m.start()] + block + "\n" + text[m.start() :] if m else text.rstrip() + "\n\n" + block
    p.write_text(text)
    return f"added {a.version} section to {a.path}"


def _t(name: str, description: str, args: type[BaseModel], func) -> Tool:  # type: ignore[no-untyped-def]
    return Tool(name, description, args, func)


CATALOG: dict[str, Tool] = {
    t.name: t
    for t in [
        _t("read_file", "Read a text file with line numbers.", ReadFile, read_file),
        _t("write_file", "Create or overwrite a file with the given content.", WriteFile, write_file),
        _t("edit_file", "Replace an exact, unique snippet of text in a file.", EditFile, edit_file),
        _t("append_file", "Append text to the end of a file.", AppendFile, append_file),
        _t("list_dir", "List files in a directory (hidden files skipped).", ListDir, list_dir),
        _t("glob_files", "Find files by glob pattern.", GlobFiles, glob_files),
        _t("grep", "Search files for a regular expression; prints file:line: text.", Grep, grep),
        _t("file_info", "Show size, line count and modification time of a path.", PathArg, file_info),
        _t("delete_file", "Delete a file.", PathArg, delete_file),
        _t("move_file", "Move or rename a file.", MoveFile, move_file),
        _t("make_dir", "Create a directory (with parents).", PathArg, make_dir),
        _t("diff_files", "Unified diff between two files.", DiffFiles, diff_files),
        _t("replace_regex", "Regex search-and-replace inside one file.", ReplaceRegex, replace_regex),
        _t("count_lines", "Count lines of code per file for a glob.", CountLines, count_lines),
        _t(
            "run_pytest",
            "Run the Python test suite with pytest -q and return the output.",
            RunPytest,
            run_pytest,
        ),
        _t("run_python", "Execute a Python snippet and return its output.", RunPython, run_python),
        _t("git_status", "Show git working tree status (short format).", NoArgs, git_status),
        _t("git_diff", "Show unstaged git changes, optionally for one path.", GitDiff, git_diff),
        _t("git_log", "Show the last n commits, one line each.", GitLog, git_log),
        _t("git_commit", "Stage all changes and create a git commit.", GitCommit, git_commit),
        _t("json_get", "Read a JSON file, optionally a nested key.", JsonGet, json_get),
        _t("json_set", "Set a nested key in a JSON file.", JsonSet, json_set),
        _t("csv_summary", "Row count and per-column statistics of a CSV file.", PathArg, csv_summary),
        _t("sqlite_query", "Run a read-only SQL query against a SQLite database.", SqliteQuery, sqlite_query),
        _t("toml_get", "Read a TOML file (e.g. pyproject.toml), optionally a nested key.", TomlGet, toml_get),
        _t("bump_version", "Bump the semantic version in pyproject.toml.", BumpVersion, bump_version),
        _t("changelog_add", "Insert a new version section into CHANGELOG.md.", ChangelogAdd, changelog_add),
    ]
}
