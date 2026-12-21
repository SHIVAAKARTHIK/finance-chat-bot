"""Score the library example: python -m text2sql_kit.examples.library.evaluate   (needs a model, see ask.py)"""
from __future__ import annotations

import asyncio
from pathlib import Path

from text2sql_kit import __version__

from .ask import HERE, build


async def evaluate(bot, repeat: int = 1):
    from text2sql_kit.evaluation.records import Labels
    from text2sql_kit.evaluation.runner import ask_text2sql, load_cases, run_cases

    labels = Labels(industry="library", environment="dev", engine=bot.settings.react_engine, model=bot.agent.llm.model, kit_version=__version__)
    return await run_cases(ask_text2sql(bot), load_cases(HERE / "questions.yaml"), labels=labels, deps=bot.deps, user=bot.everyone, repeat=repeat)


async def main() -> None:
    from text2sql_kit.evaluation.runner import to_markdown, write_reports

    run = await evaluate(build(), repeat=3)
    print(to_markdown(run))
    print("files:", *write_reports(run, Path("eval_reports")))


if __name__ == "__main__":
    asyncio.run(main())
