import shutil
from pathlib import Path

from bench.check import check
from bench.meter import prefix_kept, request_parts

FIXTURE = Path(__file__).resolve().parent.parent / "bench" / "fixtures" / "inventory"


def test_prefix_kept_is_one_for_append_only_and_drops_on_rewrite() -> None:
    first = request_parts({"tools": [1], "messages": [{"a": 1}, {"b": 2}]})
    appended = request_parts({"tools": [1], "messages": [{"a": 1}, {"b": 2}, {"c": 3}]})
    rewritten = request_parts({"tools": [1], "messages": [{"a": 1}, {"summary": 0}]})
    assert prefix_kept(first, appended) == 1.0
    assert 0 < prefix_kept(first, rewritten) < 1
    assert prefix_kept(first, request_parts({"tools": [2], "messages": [{"a": 1}]})) == 0


def test_checker_accepts_qualified_module_names_and_rejects_buggy_code(tmp_path: Path) -> None:
    work = tmp_path / "w"
    shutil.copytree(FIXTURE, work)
    (work / "pyproject.toml").write_text((work / "pyproject.toml").read_text().replace("1.2.0", "1.2.1"))
    entries = "".join(f"- `inventory.{m}`: fixed\n" for m in ("parser", "pricing", "stock", "report"))
    old = (work / "CHANGELOG.md").read_text()
    i = old.index("## [1.2.0]")
    (work / "CHANGELOG.md").write_text(
        old[:i] + f"## [1.2.1] - 2026-12-02\n\n### Fixed\n\n{entries}\n" + old[i:]
    )
    verdict = check(work, FIXTURE)
    assert verdict == {
        "tests_pass": False,  # the bugs are still there
        "version_bumped": True,
        "changelog_section": True,
        "changelog_modules": True,
        "old_section_intact": True,
    }


class _Resp:
    ok, status_code = True, 200

    def json(self) -> dict:
        return {"usage": {"prompt_tokens": 20, "completion_tokens": 1}}


def test_meter_rejects_requests_larger_than_window_like_a_provider() -> None:
    from bench.meter import Meter

    meter = Meter(window=10)
    resp = meter._post(lambda url, **kw: _Resp(), "http://llm.invalid", json={"messages": []})
    assert resp.status_code == 400 and resp.json()["error"]["code"] == "context_length_exceeded"
    assert meter.overflows == 1 and meter.records[0]["rejected"]
    assert Meter(window=None)._post(lambda url, **kw: _Resp(), "u", json={}).status_code == 200
