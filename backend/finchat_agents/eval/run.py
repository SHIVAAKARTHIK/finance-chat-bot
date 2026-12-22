r"""Ask the pack's questions, score the answers and write the results in the standard format of the kit.

Live only (Bedrock and Databricks), from the `backend` folder:

    $env:RUN_LIVE="1"; .venv\Scripts\python -m finchat_agents.eval.run --repeat 3 --save

Questions: questions.yaml of the industry pack, or --cases <file> (the file of eval.compare works too). Reports go to eval_reports/.
--save also writes scores, speed and labels to the app tables finance_chat_eval_runs and finance_chat_eval_records, for the
dashboard. --save-details adds questions, answers and SQL (company data) to finance_chat_eval_details. --print-ddl prints the
statements that create the tables; an admin runs them once.
"""
from __future__ import annotations

import argparse
import asyncio
import os
from pathlib import Path
from typing import Any

from text2sql_kit import __version__
from text2sql_kit.evaluation.records import Labels
from text2sql_kit.evaluation.runner import Ask, Case, Outcome, run_cases, to_markdown, write_reports

from ..config import BASE_DIR, Settings, get_settings, with_catalog
from ..pack import get_pack

REPORT_DIR = BASE_DIR / "eval_reports"


def ask_chatbot(orchestrator: Any, user: Any) -> Ask:
    async def ask(question: str) -> Outcome:
        env = await orchestrator.answer(question, user)
        d = env.debug
        return Outcome(status=env.status, answer=env.answer, tables=env.tables, sql=d.sql, mode=d.mode, seconds=d.latency_ms / 1000,
                       unsupported_numbers=len(d.unsupported_numbers), llm_calls=d.llm_calls, sql_calls=d.sql_calls,
                       input_tokens=d.input_tokens, output_tokens=d.output_tokens)

    return ask


def labels_of(s: Settings) -> Labels:
    model = s.anthropic_model_sql if s.claude_provider == "anthropic_api" else s.bedrock_model_sql
    engine = s.react_engine + ("+deep" if s.deep_analysis else "") + ("+silver" if not s.gold_required else "")
    return Labels(industry=s.industry, client=s.client_code, environment=s.app_env, engine=engine, model=model, kit_version=__version__,
                  pack_version=get_pack().version + (f"+knowledge.{s.knowledge_version}" if s.knowledge_version else ""))


def pack_cases(path: Path) -> list[Case]:
    import yaml

    if not path.is_file():
        raise SystemExit(f"no questions: {path} not found. Copy questions.example.yaml of the pack and write your own.")
    data = yaml.safe_load(with_catalog(path.read_text(encoding="utf-8"))) or {}
    cases = [Case.model_validate({k: v for k, v in c.items() if k != "genie_answer"}) for c in data.get("cases", [])]
    if len({c.id for c in cases}) != len(cases):
        raise SystemExit("case ids must be unique")
    return cases


def build_orchestrator() -> tuple[Any, Any]:
    """Like eval.scorecard.build_live_orchestrator, with the answer cache off: every repeat is a real answer."""
    from text2sql_kit.access import Role, UserAccess
    from ..agents.orchestrator import Orchestrator
    from ..config import Settings
    from ..guardrails import load_from_settings
    from text2sql_kit.knowledge.loader import Knowledge
    from text2sql_kit.llm.factory import response_model, sql_model
    from text2sql_kit.tools import DataDeps, TTLCache, build_mcp_client

    s = Settings(answer_cache_seconds=0.0)
    deps = DataDeps(kb=Knowledge.load(catalog=s.databricks_catalog, examples=s.sql_examples_enabled, gold=s.gold_required),
                    mcp=build_mcp_client(s), settings=s, cache=TTLCache(s.column_values_cache_seconds),
                    guardrails=load_from_settings(s))
    orch = Orchestrator(deps=deps, sql_llm=sql_model(s), response_llm=response_model(s))
    return orch, UserAccess(user_id="evaluation", role=Role(name="finance_all", domains=["*"], pii_allowed=False))


async def main_async(args: argparse.Namespace) -> None:
    from text2sql_kit.tools import warm_up

    from ..storage.aiops import build_store
    from ..storage.eval_store import save_run

    cases = [c for c in pack_cases(args.cases or get_settings().pack_path / "questions.yaml") if not args.only or c.id in args.only]
    orchestrator, user = build_orchestrator()
    store = build_store(orchestrator.settings) if args.save or args.save_details else None
    if (args.save or args.save_details) and store is None:
        raise SystemExit("cannot save: the SQL warehouse settings are missing")
    await warm_up(orchestrator.deps)
    run = await run_cases(ask_chatbot(orchestrator, user), cases, labels=labels_of(orchestrator.settings), deps=orchestrator.deps, user=user,
                          repeat=args.repeat, on_result=lambda r, d: print(f"[{r.repeat}] {r.case_id}: {r.result} ({r.status}, {r.seconds}s) {d.note}"))
    print(to_markdown(run).split("\n| Case", 1)[0])
    print("files:", *write_reports(run, REPORT_DIR))  # before saving, so a failed save loses nothing
    if store is not None:
        await save_run(store, run, details=args.save_details)
        print("saved to the app tables, run", run.summary.run_id)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cases", type=Path)
    ap.add_argument("--repeat", type=int, default=1)
    ap.add_argument("--only", nargs="*", default=[])
    ap.add_argument("--save", action="store_true")
    ap.add_argument("--save-details", action="store_true")
    ap.add_argument("--print-ddl", action="store_true")
    args = ap.parse_args()
    if args.print_ddl:
        from ..storage.eval_store import eval_ddl

        print(";\n\n".join(eval_ddl()) + ";")
        return
    if os.getenv("RUN_LIVE") != "1":
        raise SystemExit("The evaluation calls live services: set RUN_LIVE=1 first.")
    asyncio.run(main_async(args))


if __name__ == "__main__":
    main()
