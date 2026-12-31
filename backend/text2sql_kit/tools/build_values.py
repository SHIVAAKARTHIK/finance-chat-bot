"""Builds the file of stored values (knowledge/values.py) with read-only queries. Run it on a schedule:

    python -m text2sql_kit.tools.build_values          # a project with settings of its own has its own command

Which columns: described text columns of tables that can be queried, without personal data, keys and empty columns, and with at
most VALUE_INDEX_MAX_VALUES different values. Every query passes the same guardrails as a question."""
from __future__ import annotations

import asyncio
import json
import os
import re
from pathlib import Path
from typing import Any

from ..access.rbac import Role, UserAccess
from ..knowledge.models import Column, TablePage
from ..patterns import REMOVED
from ..runtime.tools import ToolError
from ..tracing.events import utcnow
from .deps import DataDeps
from .run_sql import MASK, execute_guarded

COLUMNS_PER_COUNT = 40


def indexed_columns(page: TablePage) -> list[Column]:
    empty = re.search(r"(?ms)^## Empty columns\b.*?(?=^## |\Z)", page.body)
    none = set(re.findall(r"`([^`]+)`", empty.group(0))) if empty else set()
    return [c for c in page.columns if c.type.lower().startswith(("string", "varchar", "char")) and c.meaning and not c.pii
            and c.name not in none and not c.name.upper().endswith("_KEY")]


async def _table_values(deps: DataDeps, access: UserAccess, page: TablePage, most: int) -> dict[str, list[str]]:
    columns = indexed_columns(page)
    small: list[str] = []
    for i in range(0, len(columns), COLUMNS_PER_COUNT):
        part = columns[i:i + COLUMNS_PER_COUNT]
        counts = await execute_guarded(
            "SELECT " + ", ".join(f"approx_count_distinct(`{c.name}`) AS n{k}" for k, c in enumerate(part)) + f" FROM {page.meta.fqn}",
            deps, access)
        row = counts.rows[0] if counts.rows else []
        small += [c.name for c, n in zip(part, row) if 0 < int(n or 0) <= most * 1.1]  # the count is approximate
    out = {}
    for name in small:
        found = await execute_guarded(f"SELECT DISTINCT `{name}` AS value FROM {page.meta.fqn} WHERE `{name}` IS NOT NULL LIMIT {most + 1}",
                                      deps, access)
        values = sorted(str(r[0]) for r in found.rows)
        if values and len(values) <= most and not found.truncated and not any(REMOVED in v or v == MASK for v in values):
            out[name] = values
    return out


async def build(deps: DataDeps, *, concurrency: int = 4) -> tuple[dict[str, Any], list[str]]:
    """(the index, the tables that could not be read)."""
    s = deps.settings
    most = min(s.value_index_max_values, s.sql_row_limit - 2)  # a full result page means there may be more
    access = UserAccess(user_id="value-index", role=Role(name="value-index", domains=["*"]))  # personal data stays masked
    gate, tables, failed = asyncio.Semaphore(concurrency), {}, []

    async def one(table: str) -> None:
        async with gate:
            try:
                values = await _table_values(deps, access, deps.kb.tables[table], most)
            except ToolError:
                failed.append(table)
                return
            if values:
                tables[table] = values

    await asyncio.gather(*(one(t) for t in sorted(deps.kb.searchable(None))))
    return ({"built": utcnow().isoformat(), "catalog": s.databricks_catalog, "tables": dict(sorted(tables.items()))}, sorted(failed))


async def build_file(deps: DataDeps, path: Path) -> str:
    """Build and save; one line about the result. A run that found nothing leaves the old file in place."""
    index, failed = await build(deps)
    columns = sum(len(c) for c in index["tables"].values())
    missed = f" Not read: {', '.join(failed)}." if failed else ""
    if not columns:
        raise SystemExit(f"No values found; {path.name} was not changed.{missed}")
    path.parent.mkdir(parents=True, exist_ok=True)
    draft = path.with_name(path.name + ".new")
    draft.write_text(json.dumps(index, ensure_ascii=False, indent=0), encoding="utf-8")
    os.replace(draft, path)  # the running app never sees a half-written file
    return f"{columns} columns of {len(index['tables'])} tables saved in {path.name}.{missed}"


def main() -> None:
    from ..config import get_settings
    from ..knowledge.loader import Knowledge
    from .deps import build_mcp_client

    s = get_settings()
    if s.value_index_path is None:
        raise SystemExit("Set VALUE_INDEX_FILE first.")
    deps = DataDeps(kb=Knowledge.from_settings(s), mcp=build_mcp_client(s), settings=s)
    print(asyncio.run(build_file(deps, s.value_index_path)))


if __name__ == "__main__":
    main()
