"""The scheduled job that builds the file of stored values (VALUE_INDEX_FILE), with read-only queries:

    cd backend
    .venv\\Scripts\\python -m finchat_agents.tools.build_value_index

Run it after each data load. The file holds data: keep it on the server, never in Git. The app sees a new file by itself."""
from __future__ import annotations

import asyncio

from ..config import get_settings


def main() -> None:
    from text2sql_kit.knowledge.loader import Knowledge
    from text2sql_kit.tools import DataDeps, build_mcp_client
    from text2sql_kit.tools.build_values import build_file

    from ..guardrails import load_from_settings

    s = get_settings()
    if s.value_index_path is None:
        raise SystemExit("Set VALUE_INDEX_FILE first.")
    deps = DataDeps(kb=Knowledge.from_settings(s), mcp=build_mcp_client(s), settings=s, guardrails=load_from_settings(s))
    print(asyncio.run(build_file(deps, s.value_index_path)))


if __name__ == "__main__":
    main()
