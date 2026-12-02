import dataclasses
import json
from pathlib import Path
from typing import Any

import pytest
import requests

from harness.agent import Agent
from harness.compaction import SUMMARY_HEADER, SUMMARY_PROMPT, Compactor, deterministic_summary, group_turns
from harness.config import Config
from harness.llm import Completion, LLMError, OpenAIChat

CFG = Config(base_url="http://llm.invalid/v1", api_key="k", model="m", context_window=4000, max_turns=10)


def call(i: int, name: str, args: Any) -> dict[str, Any]:
    raw = args if isinstance(args, str) else json.dumps(args)
    return {"id": f"c{i}", "type": "function", "function": {"name": name, "arguments": raw}}


class FakeLLM:
    """Replays scripted replies; records every request."""

    def __init__(self, replies: list[Completion | Exception]) -> None:
        self.replies = replies
        self.requests: list[tuple[list[dict[str, Any]], str]] = []
        self.tools_seen: list[str] = []

    def chat(
        self, messages: list[dict[str, Any]], tools: list[dict[str, Any]], tool_choice: str = "auto"
    ) -> Completion:
        self.requests.append(([dict(m) for m in messages], tool_choice))
        self.tools_seen.append(json.dumps(tools))
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


def reply(*calls: dict[str, Any], content: str = "", prompt_tokens: int = 100) -> Completion:
    msg: dict[str, Any] = {"role": "assistant", "content": content}
    if calls:
        msg["tool_calls"] = list(calls)
    return Completion(msg, {"prompt_tokens": prompt_tokens, "total_tokens": prompt_tokens + 10})


def test_parallel_calls_share_one_assistant_message_and_bad_json_goes_to_model(tmp_path: Path) -> None:
    (tmp_path / "a.txt").write_text("hello")
    llm = FakeLLM(
        [
            reply(
                call(1, "call_tool", {"name": "read_file", "arguments": {"path": "a.txt"}}),
                call(2, "bash", "{bad"),
            ),
            reply(content="done"),
        ]
    )
    result = Agent(CFG, llm, tmp_path).run("task")
    assert result.status == "done" and result.final_text == "done"
    roles = [m["role"] for m in result.messages]
    assert roles == ["system", "user", "assistant", "tool", "tool", "assistant"]
    assert len(result.messages[2]["tool_calls"]) == 2
    assert "hello" in result.messages[3]["content"]
    assert "not valid JSON" in result.messages[4]["content"]


def test_unknown_tool_and_invalid_meta_args_are_reported(tmp_path: Path) -> None:
    llm = FakeLLM([reply(call(1, "rm_rf", {}), call(2, "load_skill", {})), reply(content="ok")])
    msgs = Agent(CFG, llm, tmp_path).run("task").messages
    assert msgs[3]["content"].startswith("Error: unknown tool 'rm_rf'")
    assert msgs[4]["content"].startswith("Error: invalid arguments for load_skill: name")


def test_identical_calls_warn_then_stop(tmp_path: Path) -> None:
    llm = FakeLLM([reply(call(i, "bash", {"command": "true"})) for i in range(6)])
    result = Agent(CFG, llm, tmp_path).run("task")
    assert result.status == "loop" and result.turns == 5
    assert "same results 3 times recently" in result.messages[7]["content"]


def test_meta_tool_called_through_call_tool_with_namespace(tmp_path: Path) -> None:
    bad = call(1, "call_tool", {"name": "functions.bash", "arguments": {"command": "echo hi"}})
    msgs = Agent(CFG, FakeLLM([reply(bad), reply(content="ok")]), tmp_path).run("task").messages
    assert msgs[3]["content"] == "Exit code: 0\nhi\n"


def test_nested_call_tool_is_unwrapped(tmp_path: Path) -> None:
    (tmp_path / "a.txt").write_text("hello")
    inner = {"name": "read_file", "arguments": {"path": "a.txt"}}
    nested = call(1, "call_tool", {"name": "functions.call_tool", "arguments": inner})
    msgs = Agent(CFG, FakeLLM([reply(nested), reply(content="ok")]), tmp_path).run("task").messages
    assert "hello" in msgs[3]["content"]


def test_alternating_calls_are_detected_as_loop(tmp_path: Path) -> None:
    cmds = ["ls", "pwd"] * 5
    llm = FakeLLM([reply(call(i, "bash", {"command": c})) for i, c in enumerate(cmds)])
    assert Agent(CFG, llm, tmp_path).run("task").status == "loop"


def test_llm_error_stops_with_status(tmp_path: Path) -> None:
    result = Agent(CFG, FakeLLM([LLMError("HTTP 401")]), tmp_path).run("task")
    assert result.status == "llm_error"


def _history(groups: int, size: int) -> list[dict[str, Any]]:
    msgs: list[dict[str, Any]] = [{"role": "system", "content": "S"}, {"role": "user", "content": "T"}]
    for i in range(groups):
        msgs.append(
            {"role": "assistant", "content": None, "tool_calls": [call(i, "bash", {"command": "ls"})]}
        )
        msgs.append({"role": "tool", "tool_call_id": f"c{i}", "content": "x" * size})
    return msgs


def test_group_turns_keeps_tool_results_with_their_call() -> None:
    groups = group_turns(_history(3, 10)[2:])
    assert [[m["role"] for m in g] for g in groups] == [["assistant", "tool"]] * 3


def test_compact_keeps_head_and_recent_pairs_and_fits_target() -> None:
    comp = Compactor(window=4000)
    msgs = _history(20, 600)
    out = comp.compact(msgs, summarize=lambda h: "SUMMARY", loaded_schemas='{"name": "edit_file"}')
    assert out is not None
    assert out[:2] == msgs[:2]
    assert out[2]["content"].startswith(SUMMARY_HEADER) and "edit_file" in out[2]["content"]
    tail = out[3:]
    assert tail == msgs[len(msgs) - len(tail) :] and tail[0]["role"] == "assistant"
    ids = {c["id"] for m in tail if m["role"] == "assistant" for c in m["tool_calls"]}
    assert ids == {m["tool_call_id"] for m in tail if m["role"] == "tool"}
    assert not comp.needed(sum(len(json.dumps(m)) for m in out) // 4)


def test_compaction_note_carries_git_status(tmp_path: Path) -> None:
    import subprocess

    git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    (tmp_path / "fixed.py").write_text("x = 1\n")
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run([*git, "add", "-A"], cwd=tmp_path, check=True)
    subprocess.run([*git, "commit", "-qm", "init"], cwd=tmp_path, check=True)
    (tmp_path / "fixed.py").write_text("x = 2\n")
    (tmp_path / "new.py").write_text("y = 1\n")
    note = Agent(CFG, FakeLLM([reply(content="S")]), tmp_path)._compact(_history(20, 600), context=0)
    assert note is not None
    content = note[2]["content"]
    assert (
        "M fixed.py" in content and "?? new.py" in content and "+x = 2" in content
    )  # what changed, not only where


def test_second_compaction_carries_over_the_first_summary() -> None:
    first = Compactor(window=4000).compact(_history(20, 600), summarize=lambda h: "FIXED parser and stock")
    assert first is not None
    second_history = [*first, *_history(20, 600)[2:]]
    seen: list[list[dict[str, Any]]] = []

    def summarize(history: list[dict[str, Any]]) -> str:
        seen.append(history)
        return "new"

    Compactor(window=4000).compact(second_history, summarize=summarize)
    assert "FIXED parser and stock" in str(seen[0])  # the LLM sees the previous summary...
    assert "carry over every item" in SUMMARY_PROMPT  # ...and is told to keep it
    fallback = deterministic_summary(second_history[2:], limit=5000)
    assert "FIXED parser and stock" in fallback  # the deterministic fallback keeps it whole


def test_compact_falls_back_to_deterministic_summary() -> None:
    def broken(_: list[dict[str, Any]]) -> str:
        raise LLMError("down")

    out = Compactor(window=4000).compact(_history(20, 600), summarize=broken)
    assert out is not None and 'bash({"command": "ls"}) -> xxx' in out[2]["content"]


def test_compact_returns_none_when_only_one_group() -> None:
    assert Compactor(window=4000).compact(_history(1, 50_000), summarize=lambda h: "s") is None


def test_deterministic_summary_is_bounded() -> None:
    assert len(deterministic_summary(_history(50, 10)[2:], limit=300)) <= 300


def test_agent_compacts_with_cache_friendly_summary_request(tmp_path: Path) -> None:
    (tmp_path / "big.txt").write_text("y" * 2000)

    def cat(i: int, prompt_tokens: int) -> Completion:
        return reply(call(i, "bash", {"command": f"cat big.txt # {i}"}), prompt_tokens=prompt_tokens)

    # Context crosses 75% of the 8000-token window before turn 6; the summary request still fits.
    turns = [cat(i, 1000 + 1200 * i) for i in range(5)]
    llm = FakeLLM([*turns, reply(content="SUMMARY"), cat(5, 1200), reply(content="fin")])
    agent = Agent(dataclasses.replace(CFG, context_window=8000), llm, tmp_path)
    agent.registry.loaded_skills.add("release-notes")
    result = agent.run("task")
    assert result.status == "done" and result.compactions == 1
    before, (summary_request, choice) = llm.requests[4][0], llm.requests[5]
    assert choice == "none"
    assert summary_request[: len(before)] == before  # same prefix as the main loop -> cache hit
    assert summary_request[-1]["content"] == SUMMARY_PROMPT
    after = llm.requests[6][0]
    assert after[2]["content"].startswith(SUMMARY_HEADER) and "SUMMARY" in after[2]["content"]
    assert agent.registry.loaded_skills == {
        "release-notes"
    }  # unfinished and small: carried over, gate stays open
    assert "# Release notes" in after[2]["content"]
    assert [e["turn"] for e in result.journal if e.get("event") == "compaction"] == [6]
    assert sum(1 for m in result.journal if m.get("role") == "tool") == 6  # nothing lost from the journal


def test_summary_that_would_not_fit_is_deterministic(tmp_path: Path) -> None:
    (tmp_path / "big.txt").write_text("y" * 2000)
    calls = [
        reply(call(i, "bash", {"command": f"cat big.txt # {i}"}), prompt_tokens=p)
        for i, p in [(0, 500), (1, 3200)]
    ]
    llm = FakeLLM([*calls, reply(content="fin")])  # no LLM summary reply is scripted: none may be requested
    result = Agent(CFG, llm, tmp_path).run("task")
    assert result.status == "done" and result.compactions == 1
    assert all(choice == "auto" for _, choice in llm.requests)


def test_same_call_with_new_result_is_not_a_loop(tmp_path: Path) -> None:
    script = "n=$(cat n 2>/dev/null || echo 0); echo $((n+1)) > n; cat n"
    llm = FakeLLM([*(reply(call(i, "bash", {"command": script})) for i in range(6)), reply(content="ok")])
    assert Agent(CFG, llm, tmp_path).run("task").status == "done"


def test_binary_output_does_not_crash(tmp_path: Path) -> None:
    llm = FakeLLM([reply(call(1, "bash", {"command": "printf '\\377'"})), reply(content="ok")])
    msgs = Agent(CFG, llm, tmp_path).run("task").messages
    assert msgs[3]["content"] == "Exit code: 0\n\ufffd"


class FakeResponse:
    def __init__(self, status: int, body: dict[str, Any] | None = None) -> None:
        self.status_code, self.ok, self._body, self.text = status, status < 400, body or {}, "err"

    def json(self) -> dict[str, Any]:
        return self._body


def test_llm_retries_transient_errors_then_succeeds(monkeypatch: pytest.MonkeyPatch) -> None:
    ok = {"choices": [{"message": {"role": "assistant", "content": "hi"}}], "usage": {"prompt_tokens": 3}}
    script: list[Any] = [requests.ConnectionError(), FakeResponse(503), FakeResponse(200, ok)]
    seen: list[float] = []

    def post(url: str, **kw: Any) -> Any:
        seen.append(kw["timeout"])
        item = script.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    monkeypatch.setattr(requests, "post", post)
    completion = OpenAIChat(CFG, sleep=lambda s: None).chat([], [])
    assert completion.content == "hi" and seen == [CFG.http_timeout] * 3


def test_llm_does_not_retry_client_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[int] = []
    monkeypatch.setattr(requests, "post", lambda url, **kw: calls.append(1) or FakeResponse(401))
    with pytest.raises(LLMError, match="HTTP 401"):
        OpenAIChat(CFG, sleep=lambda s: None).chat([], [])
    assert calls == [1]


def test_config_repr_hides_key() -> None:
    assert "k'" not in repr(CFG) and "api_key" not in repr(CFG)


def test_tools_array_is_identical_on_every_request(tmp_path: Path) -> None:
    llm = FakeLLM([reply(call(1, "load_skill", {"name": "release-notes"})), reply(content="ok")])
    Agent(CFG, llm, tmp_path).run("task")
    assert len(set(llm.tools_seen)) == 1
    names = {t["function"]["name"] for t in json.loads(llm.tools_seen[0])}
    assert names == {"bash", "search_tools", "load_skill", "call_tool", "read_file", "edit_file", "grep"}


def test_only_unfinished_skill_procedures_are_carried_over(tmp_path: Path) -> None:
    from harness.registry import Registry

    reg = Registry(tmp_path)
    reg.load_skill("release-notes")
    reg.load_skill("python-debugging")  # no final tool: never carried, gate resets as before
    assert reg.unfinished_procedures(budget_tokens=400) == ["release-notes"]
    assert reg.unfinished_procedures(budget_tokens=100) == []  # does not fit the budget
    agent = Agent(dataclasses.replace(CFG, context_window=8000), FakeLLM([reply(content="S")]), tmp_path, reg)
    note = agent._compact(_history(20, 600), context=0, carried=["release-notes"])
    assert (
        note is not None
        and "# Release notes" in note[2]["content"]
        and "# Python debugging" not in note[2]["content"]
    )
    (tmp_path / "CHANGELOG.md").write_text("# Changelog\n")
    args = {"version": "1.0.1", "section": "Fixed", "date": "2026-12-02", "entries": ["`a`: b"]}
    assert reg.call_tool("changelog_add", args).startswith("added")  # the final tool succeeded
    assert reg.unfinished_procedures(budget_tokens=400) == []  # completed: nothing to carry


def test_skill_is_carried_only_when_the_tail_keeps_enough_room(tmp_path: Path) -> None:
    from harness.registry import Registry

    def carried(window: int) -> list[str]:
        reg = Registry(tmp_path)
        reg.load_skill("release-notes")  # unfinished: its final tool has not run
        agent = Agent(dataclasses.replace(CFG, context_window=window), FakeLLM([]), tmp_path, reg)
        return agent._skills_to_carry(_history(3, 100))

    assert carried(16384) == ["release-notes"]  # a big window leaves room for the tail
    assert carried(8000) == []  # a small one does not: the gate resets instead
