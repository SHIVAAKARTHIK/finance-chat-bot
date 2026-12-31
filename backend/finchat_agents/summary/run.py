"""The summary job, started by hand or by an outside scheduler. The app can also start it every day by itself
(SUMMARY_SCHEDULE_ENABLED, see schedule.py); use one of the two, not both.

    cd backend
    .venv\\Scripts\\python -m finchat_agents.summary.run [--domain recon --domain subledger] [--dry-run] [--trigger schedule]

--dry-run prints the cards and writes nothing. A real run needs finance_chat_summary_runs / finance_chat_summary_cards
(Karthik creates them); if they are missing it stops with a clear message.
"""
from __future__ import annotations

import argparse
import asyncio
import datetime as dt
import sys
from typing import Any

from ..config import Settings, get_settings


class NoServiceRole(RuntimeError):
    pass


async def run_job(s: Settings, *, deps: Any = None, store: Any = None, domains: list[str] | None = None, dry_run: bool = False,
                  trigger: str = "manual", run_id: str | None = None, today: dt.date | None = None) -> Any:
    """One run. `deps` and `store`: those of a running app; without them they are made from the settings."""
    from text2sql_kit.access.rbac import AccessConfig
    from ..agents.specialists import build_sql_agent
    from ..guardrails import load_from_settings
    from text2sql_kit.knowledge.loader import Knowledge
    from text2sql_kit.llm.factory import response_model, sql_model
    from ..storage.aiops import build_store
    from ..storage.summary_store import SummaryStore
    from text2sql_kit.tools import DataDeps, TTLCache, build_data_tools, build_mcp_client
    from .cards import CardWriter
    from .facts import load_config
    from .pipeline import run_summary

    cfg = load_config(s.summary_metrics_path, s.databricks_catalog)
    access = AccessConfig.load(s.rbac_path).service_access()
    if not access.has_access:
        raise NoServiceRole("The access file has no service_role; the summary agent cannot read data.")
    if deps is None:
        deps = DataDeps(kb=Knowledge.from_settings(s), mcp=build_mcp_client(s), settings=s,
                        cache=TTLCache(s.column_values_cache_seconds), guardrails=load_from_settings(s))
    if store is None and not dry_run:
        base = build_store(s)
        store = SummaryStore.from_store(base) if base else None
    sql_agent = build_sql_agent(sql_model(s), build_data_tools(deps), deps.kb)
    return await run_summary(cfg=cfg, deps=deps, sql_agent=sql_agent, card_writer=CardWriter(response_model(s)), access=access,
                             store=store, domains=domains, dry_run=dry_run, trigger=trigger, run_id=run_id, today=today)


async def main_async(args: argparse.Namespace) -> int:
    from ..storage.summary_store import SummaryTablesMissing
    from .pipeline import cards_markdown

    try:
        result = await run_job(get_settings(), domains=args.domain or None, dry_run=args.dry_run, trigger=args.trigger)
    except NoServiceRole as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except SummaryTablesMissing as exc:
        print(str(exc), file=sys.stderr)
        return 3
    print(cards_markdown(result))
    return 0 if result.status != "failed" else 1


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--domain", action="append", help="limit to these domains (repeatable)")
    ap.add_argument("--dry-run", action="store_true", help="print cards, write nothing")
    ap.add_argument("--trigger", choices=["schedule", "manual"], default="manual")
    raise SystemExit(asyncio.run(main_async(ap.parse_args())))


if __name__ == "__main__":
    main()
