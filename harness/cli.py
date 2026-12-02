"""CLI: `harness "<task>" [--workdir DIR]`."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from harness.agent import Agent
from harness.config import Config, ConfigError, load_dotenv
from harness.llm import OpenAIChat


def main() -> None:
    parser = argparse.ArgumentParser(description="Coding agent with dynamic tools and compaction.")
    parser.add_argument("task")
    parser.add_argument("--workdir", type=Path, default=Path.cwd())
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    load_dotenv()
    try:
        cfg = Config.from_env()
    except ConfigError as e:
        sys.exit(f"config error: {e}")
    result = Agent(cfg, OpenAIChat(cfg), args.workdir).run(args.task)
    sys.stdout.write(
        f"{result.final_text}\n[status={result.status} turns={result.turns} "
        f"compactions={result.compactions}]\n"
    )
    sys.exit(0 if result.status == "done" else 1)


if __name__ == "__main__":
    main()
