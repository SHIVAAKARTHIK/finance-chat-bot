from __future__ import annotations

import os

# The tests write table names with this catalog; the app takes it from DATABRICKS_CATALOG (set before settings load).
os.environ["DATABRICKS_CATALOG"] = "lakehouse_mvpai"

import finchat_agents  # noqa: E402,F401  (first: it gives the kit its settings, whatever this folder is called)
from text2sql_kit.testing import add_tool, fake_sql_tool, handle, make_ctx, sink, sleeper  # noqa: E402,F401
