# AGENTS.md

Instructions for coding agents working in this repository.

## What this is
A coding-agent harness (`harness/`) with dynamic tool/skill loading and context compaction, the original
single-file harness kept verbatim as the baseline (`baseline/agent.py`), and a benchmark (`bench/`) that
runs both on the same fixture tasks and measures tokens, cache hits and success.

## Commands
- Setup: `uv sync`
- Checks before every commit: `uv run ruff format . && uv run ruff check . && uv run pytest -q`
- Agent: `uv run harness "<task>" --workdir DIR` (needs `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`; `.env` is read)
- Benchmark: `uv run bench --variant baseline|harness --fixture inventory|inventory_long --runs 3`
  (`CONTEXT_WINDOW` sets the simulated window), table: `uv run python -m bench.report`

## Rules
- `SPEC.md` is the contract. Nothing beyond it; out-of-scope items go to README "Not done".
- Never modify `baseline/agent.py` (the "before"); the runner only replaces module attributes.
- Never modify fixtures under `bench/fixtures/` while benchmark runs are in progress; runs copy them.
- Tests never call the network or spend tokens: use the fake LLM in `tests/test_agent.py`.
- The `tools` array and system prompt must stay byte-identical within a session (prompt cache).
  Anything dynamic reaches the model as a tool result or a message appended at the end.
- Tool errors the model can fix are returned as tool results (`Error: ...`); harness failures
  (HTTP, limits, overflow) are handled in code and end the run with a status.
- Secrets only from env; never log `Config.api_key`; never commit `.env` or `runs/`.
- Python 3.12, type hints everywhere, `logging` not `print`, every external call has a timeout.
- Small steps: one part, its tests, one Conventional Commit. Do not touch `git config`, do not push.
