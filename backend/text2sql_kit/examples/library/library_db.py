"""A tiny database for the example: SQLite in memory. It shows what the kit needs from a database: one `query` method."""
from __future__ import annotations

import sqlite3

import sqlglot
from sqlglot import exp

from text2sql_kit.tools.mcp_client import ColumnInfo, McpQueryError, QueryResult

LOANS = [(1, 1, "North", "2026-06-10", None), (2, 1, "North", "2026-06-20", None), (3, 2, "South", "2026-06-15", "2026-06-14"),
         (4, 3, "South", "2026-06-25", None), (5, 2, "South", "2026-07-20", None)]
MEMBERS = [(1, "Asha Example", "asha@example.org", "adult"), (2, "Ben Example", "ben@example.org", "child"),
           (3, "Chen Example", "chen@example.org", "senior")]


class LibraryDatabase:
    def __init__(self) -> None:
        self.queries: list[str] = []
        self._db = sqlite3.connect(":memory:")
        self._db.execute("CREATE TABLE loans (loan_id INT, member_id INT, branch TEXT, due_date TEXT, returned_on TEXT)")
        self._db.execute("CREATE TABLE members (member_id INT, full_name TEXT, email TEXT, age_group TEXT)")
        self._db.executemany("INSERT INTO loans VALUES (?,?,?,?,?)", LOANS)
        self._db.executemany("INSERT INTO members VALUES (?,?,?,?)", MEMBERS)

    async def query(self, sql: str, *, timeout_s: float | None = None) -> QueryResult:
        self.queries.append(sql)
        tree = sqlglot.parse_one(sql, read="databricks")
        for table in tree.find_all(exp.Table):  # SQLite has no catalogs or schemas
            table.set("db", None)
            table.set("catalog", None)
        for cast in list(tree.find_all(exp.Cast)):  # dates are text in SQLite
            if cast.to.this == exp.DataType.Type.DATE:
                cast.replace(cast.this)
        try:
            cur = self._db.execute(tree.sql(dialect="sqlite"))
        except sqlite3.Error as exc:
            raise McpQueryError(str(exc)) from exc
        return QueryResult(columns=[ColumnInfo(name=d[0], type="STRING") for d in cur.description], rows=[list(r) for r in cur.fetchall()])
