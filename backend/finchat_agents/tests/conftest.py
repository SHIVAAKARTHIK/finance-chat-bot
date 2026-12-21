from __future__ import annotations

import os

# The tests write table names with this catalog; the app takes it from DATABRICKS_CATALOG (set before settings load).
os.environ["DATABRICKS_CATALOG"] = "lakehouse_mvpai"

from text2sql_kit.testing import add_tool, fake_sql_tool, handle, make_ctx, sink, sleeper  # noqa: E402,F401
