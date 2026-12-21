"""The kit in a project that has nothing to do with finance. From the folder that holds text2sql_kit:

    python -m text2sql_kit.examples.library.ask "How many books are overdue per branch on 2026-06-30?"

Needs a model: AWS settings for Bedrock, or CLAUDE_PROVIDER=anthropic_api and ANTHROPIC_API_KEY. The data is a small SQLite
database in memory. REACT_ENGINE chooses the SDK: own or anthropic_sdk.
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

from text2sql_kit.app import Text2SQL
from text2sql_kit.config import DataProfile, Entity, KitSettings, Layers

HERE = Path(__file__).parent


def build(llm=None, database=None, **settings) -> Text2SQL:
    own = KitSettings(knowledge_dir=str(HERE / "knowledge_base"), databricks_catalog="library", **settings)
    profile = DataProfile(layers=Layers(detail="silver"), entity=Entity(one="branch", many="branches"))
    if database is None:
        from text2sql_kit.config import use_settings

        use_settings(own, profile)  # before the database module, which imports parts of the kit
        from .library_db import LibraryDatabase

        return Text2SQL(llm=llm, database=LibraryDatabase(), about="a public library: loans and members")
    return Text2SQL(settings=own, profile=profile, llm=llm, database=database, about="a public library: loans and members")


async def main() -> None:
    answer = await build().ask(" ".join(sys.argv[1:]) or "How many books are overdue per branch on 2026-06-30?")
    print(f"[{answer.status}] {answer.answer}\n\n{answer.how_calculated}\n\nSQL:\n" + "\n".join(answer.sql))


if __name__ == "__main__":
    asyncio.run(main())
