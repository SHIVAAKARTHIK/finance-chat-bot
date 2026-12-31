"""The rules the code enforces, also said in the prompts (SHARED_POLICY_ENABLED), so an agent plans with them. The figures and the
optional rules come from the settings: the text never promises something that is switched off."""
from __future__ import annotations

from ..config import Settings
from ..pack import get_pack
from .specialists import load_prompt


def policy_text(s: Settings) -> str:
    text = load_prompt("shared_policy").format(sql_calls=s.agent_max_sql_calls, seconds=round(s.agent_max_seconds),
                                               row_limit=s.sql_row_limit, rows_shown=min(s.sql_rows_to_model, s.sql_row_limit))
    optional = [
        (s.sql_check_columns, "A column that is not on its table's page is refused."),
        (s.sql_check_values, "A filter on a value the column does not hold is refused once: look the spelling up first."),
        (s.sql_source_rules, f"A table that holds only some {get_pack().entity.many} needs the {get_pack().entity.one} in the query, and a "
                             "table's usual filter is added or asked for."),
        (s.sql_routed_tables, "A table of a business area the question is not about is refused once."),
        (bool(s.sql_problem_cap), f"After {s.sql_problem_cap} refused, failed or empty queries no more are run."),
        (s.cited_numbers_enforce_enabled, "Numbers count only when they are in a result you name in `result_ids`."),
        (bool(s.agent_max_llm_calls), f"At most {s.agent_max_llm_calls} model calls for one question, all agents together."),
        (bool(s.analyst_max_sql_tasks), f"One analysis may give the SQL agent at most {s.analyst_max_sql_tasks} tasks."),
    ]
    return "\n".join([text, *(f"- {line}" for on, line in optional if on)])
