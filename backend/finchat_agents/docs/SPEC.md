# Finance Chat v3: build spec (source of truth)

Last updated: 23 Dec 2026. This file replaces the earlier plan where they differ. If something here is unclear, ask Karthik; do not guess.

## 1. What we are building

A multi-agent ReAct assistant that answers questions over the Databricks catalog `lakehouse_mvpai`
(about 50 tables in `silver`, about 72 in `gold`), answers general questions from model knowledge,
and follows multi-step instructions a user pastes into the chat. Agents choose the tables, write the
SQL, repair it, and explain the result. Latency is accepted in exchange for answering more questions.

v3 **fully replaces v2** (the LangGraph / KPI / JSON-spec pipeline). v2 is deleted once v3 passes the
question bank. Copy any reusable v2 piece into v3 first; never import from v2.

Out of scope: web search, writing to `silver` or `gold`, KPI layer, row-level entity filters.

## 2. Fixed decisions

| Topic | Decision |
|---|---|
| Location | New package `backend/finchat_agents/`. FastAPI wiring only at the end, as a new endpoint. |
| Orchestration | Our own ReAct loop. **No LangGraph, no LangChain.** |
| Models (both on AWS Bedrock) | `BEDROCK_MODEL_SQL` = Claude Sonnet 4.5 (`us.anthropic.claude-sonnet-4-5-20250929-v1:0`) for supervisor, catalog, SQL, analyst, investigator. `BEDROCK_MODEL_RESPONSE` = gpt-oss-120b (`openai.gpt-oss-120b-1:0`) for routing, final wording, summaries, titles. |
| SDKs | `anthropic` (`AnthropicBedrock`) for Claude. For gpt-oss: `openai` SDK against Bedrock's OpenAI-compatible endpoint **if** tool calling works there in our region, otherwise `boto3` Converse. Check latest versions before pinning. |
| Data access | Databricks **DBSQL MCP server** (`/api/2.0/mcp/sql`). Agents may only use `execute_sql_read_only` and `poll_sql_result`. Never `execute_sql`. See `docs/MCP_NOTES.md`. |
| Auth | Service principal, OAuth client credentials (Entra ID), scope `2ff814a6-3304-4ab8-85cb-cd0e6f879c1d/.default`. Token lasts about 1 hour: refresh before expiry. No personal access tokens. |
| App storage | `finance_chat_*` tables in APP_CATALOG.APP_SCHEMA (default: the data catalog, schema `aiops`; never a data layer), from `reference/aiops/finance_chat_memory_delta.sql`, written with `databricks-sql-connector` using the same service principal (MCP is read-only). |
| Access control | Role by Entra object ID or group name (from `finchat_pack_insurance/rbac.yaml`). Role lists domains. Every table has one domain tag. A query touching a table outside the user's domains is refused. Unknown user = no access. |
| Row-level filters | **None.** No engagement key, legal entity, parent entity or data area filters anywhere. |
| KPIs | None: no KPI search, registry or routing. Standard metric definitions, if needed, go in the glossary and examples library. A governed `lookup_metric` tool may be added later as a hint the agent can use or ignore. |
| Modes | One runtime, two modes: fast path for simple single-domain questions, full ReAct loop for complex ones or when the fast path fails (section 3). |
| SQL display | Never shown to users. Every data answer has a business-language `how_calculated`. SQL is kept in traces. |
| Ambiguity | Ask a clarification question whenever the request is not clear enough to answer correctly (decided 2026-12-01), at any stage: routing (before data is read), the quick SQL step, or the analysis. Examples: an unclear word or reference, an item that matches several, two readings with clearly different answers, or a data question that names no company (`CLARIFY_MISSING_COMPANY`, default true, covers only this company question; choices are read from the data and "all companies" is always offered). No company is ever assumed. Not asked: what rules or definitions decide, a missing period, doubts that would not change the answer. |
| General questions | Any topic, from model knowledge, no web. Labelled as general knowledge. Never used for our numbers. |
| Actions | `export_excel` and `save_report` only, chosen per request. Nothing is sent or shared automatically. |
| Chat history | One chat window. Recent turns verbatim plus a rolling summary once a token threshold is passed. At 30 questions: tell the user the limit is reached and start a new conversation seeded with the summary. |
| Optional features | Decided 2026-12-23: one switch per feature in `config.py`, off by default, set per deployment. Never a branch per feature; branches are only for industries (`ci/README.md`). |
| Chat memory switches | Decided 2026-12-23: `CONVERSATION_HISTORY_ENABLED` (on), `TURN_DIGEST_ENABLED` and `SUMMARY_PROVENANCE_ENABLED` (off until compared on Dev). They only keep old figures out of new answers; every figure is still queried. |
| Answer checks | Added 2026-12-23, each a switch, off until compared on Dev: column check, business area check, rules about single tables (`source_rules.yaml` of the knowledge base: tables that hold only some companies, usual filters) and problem limit before a query is sent; result cells filled in by code, cited numbers only, reported gaps, contradicting sources, trust label and "data as of" on the answer. The answer has two new fields, `trust_label` and `data_as_of`, empty when switched off. |
| Summary job | Improved 2026-12-23: changes are ranked by amount and percentage together, periods that have not ended are left out, related groups share one card, the reasons of a change come from queries in `summary_metrics.yaml` and are written by code, and each area has a short overview (a `highlight` card, rank 0). Silver tables only. The tables did not change. Daily start inside the app: `SUMMARY_SCHEDULE_ENABLED` (off), one run per day over all instances, agreed through `finance_chat_summary_runs`. Details: `docs/laptop_changes/summary_job.md`. |
| Finding data | Added 2026-12-23, each a switch, off until compared on Dev: only examples that fit, shortened pages of wide tables, a table plan made in code when the tables are certain, the plan handed to the SQL agent as written, a layer filter for tests, and an index of stored values. The index is a file built by a scheduled job with read-only queries (`tools/build_value_index.py`). It holds client data, never personal-data columns, and stays out of Git. |
| Conversation and safety | Added 2026-12-23, each a switch, off until compared on Dev. A follow-up that only changes the period or the company is completed in code (`agents/followup.py`); every other one stays with the supervisor. A chat that was quiet too long starts fresh, worked out from the stored times, nothing is written. A copy of running chats in the process (`memory/recent_copy.py`) covers answers that are not saved yet; the database stays the source, so several instances can run. Values from the database reach the models in a marked block, with a note when one reads like an instruction; nothing is removed. The limits the code enforces can also be said in the prompts. The chat can be switched off by a setting or, without a restart, by a file (`api/chat_switch.py`). |
| Speed, size and cost | Added 2026-12-23, each a setting; the defaults change nothing. A limit of model calls per question (all agents; each running agent may make one closing call, and the answer is always written), a smaller limit for one query result, request limits worked out from what a model can take and per agent, removal of an old result when the same query ran again, and a task limit for the analyst. The same question asked again in the same chat within some minutes is worked out again instead of taken from the cache. The versions of prompts, knowledge and guardrails can be stored with each question (`versions.py`, a step in the events table, no new column). `eval/promote.py` drafts test cases from accepted feedback; it only reads. |
| Language | English only. |
| UI | Existing UI stays; it renders only the final answer. Produce step events anyway (logged, streamable later). |
| Latency targets | General < 10 s; simple data < 30 s; analysis < 2 min; workflows < 5 min. |
| Answer model | Decided 2026-12-03: `ANSWER_MODEL` = `claude` (default: `BEDROCK_MODEL_SQL` writes the final answer and answers general questions) or `gpt-oss`. Summaries and titles use `BEDROCK_MODEL_RESPONSE` (gpt-oss, or a Claude model id to use no gpt-oss at all). This replaces "gpt-oss for final wording" above. |
| Silent gpt-oss | Decided 2026-12-03: if gpt-oss has not replied after `ANSWER_TIMEOUT_SECONDS` (default 30, 0 = off), Claude replies instead. Retries are logged as `llm_retry`. The table search stops after `CATALOG_MAX_STEPS` model calls (default 6). |
| Same question, same answer | Decided 2026-12-04: a request that makes sense on its own is never rewritten (with no earlier turns, code keeps it as typed). Total revenue with no period or breakdown is the year to date figure of the business summary (US_GAAP unless named; confirmed by Karthik); named periods, breakdowns, expenses and net income come from the income statement. Caveats are shown once, as notes, and are saved with the answer. |
| Users | Internal KPMG only. |

## 3. Architecture

```
user -> API -> Supervisor (Sonnet)
                 |-- ask_catalog_agent   -> search_tables, describe_table, get_join_path, get_column_values, get_glossary
                 |-- ask_sql_agent       -> describe_table, get_column_values, run_sql, resolve_period, resolve_entity
                 |-- ask_analyst_agent   -> ask_sql_agent (per sub-query), calculate
                 |-- ask_knowledge_agent -> model only (+ get_glossary)
                 |-- ask_action_agent    -> export_excel, save_report
                 '-- final answer (gpt-oss wording) + how_calculated + number check
run_sql -> guardrails (code) -> MCP execute_sql_read_only / poll_sql_result -> Databricks
```

Agents are exposed to the supervisor as tools; each call gets a fresh context and returns a structured
result (answer text, rows sample, SQL, notes). Only the supervisor talks to the user.

### Two modes in one runtime (no LangGraph)

Orchestration is plain Python: our ReAct loop (`text2sql_kit/engines/python_loop.py`; the reusable parts are in `text2sql_kit`, which knows nothing of this chatbot), `asyncio` for parallel calls and
timeouts, and pydantic models for state. A "node" is a function, an "edge" is an `if`, state is a pydantic object.

1. **Classify** inside the supervisor's first step (no separate router LLM call): `general`, `simple_data`
   (one domain, likely one table or one approved join, no multi-step analysis, no workflow), or `complex`
   (analysis, comparisons across queries, workflows, actions, or unclear).
2. **Fast path** for `simple_data`: a fixed Python sequence using the same tools and guardrails:
   `search_tables` -> SQL agent writes SQL (1 LLM call) -> `run_sql` -> if error or empty, repair once ->
   answer writer (1 LLM call). Target about 3 LLM calls.
3. **Escalate** to the full ReAct loop when the fast path returns nothing usable or the question is
   `complex`. The loop starts with what the fast path already found (tables, SQL tried, error), never from scratch.
4. `general` goes straight to the knowledge agent.

There is **no KPI search, KPI registry or KPI routing** in either mode. Both modes search tables only.
Record per answer which mode ran (`fast` / `react` / `fast->react`) in the trace for latency analysis.

## 4. Guardrails (code inside tools; prompts cannot bypass them)

1. Read-only: sqlglot parses the SQL; exactly one SELECT/WITH statement.
2. Allowed tables: only tables in the catalog index (`lakehouse_mvpai.silver.*`, `lakehouse_mvpai.gold.*`).
3. Role access: every table in the query must be in a domain the user's role allows.
4. PII: columns flagged `pii: true` are masked in returned rows unless the role allows PII
   (default: no role allows PII until Karthik confirms).
5. Limits: row limit (default 1,000 returned, 50 shown to the model), query timeout, max SQL calls per question.
6. Numbers come from data: numbers in the final answer must appear in tool results (allow rounding);
   otherwise rewrite once, then add a caveat.
7. Errors are returned to the agent as plain, fixable messages ("table X is not in the catalog; did you mean Y?").
8. Audit: every LLM call and tool call is an event row in `finance_chat_message_events`.

## 5. Knowledge layer

Lives in `backend/finchat_knowledge/insurance/` (a repository of its own, one folder per INDUSTRY; prompts stay in the chatbot, industry wording in the pack's `pack.yaml`; the code that reads it is `text2sql_kit/knowledge/`) as reviewed Markdown + YAML, generated then edited by people:

- `tables/<schema>.<table>.md`: purpose, layer, domain, grain, keys, columns (type, meaning, synonyms,
  real values, pii flag), joins, known issues, 2-3 verified examples. Format: `reference/semantic_pages/`.
- `INDEX.md` + search index: one line per table (domain, layer, grain, purpose).
- `joins.yaml`: approved join keys (composite keys in full), including gold-to-silver lineage.
- `glossary.md`: business terms -> tables, columns, filters.
- `rules.md`: query conventions (balances are point-in-time, never summed across periods; prefer gold; etc.).
- `examples.yaml`: verified question -> SQL pairs, retrieved by similarity as few-shot examples.

Source for 122 tables: the Excel from `scripts/export_table_catalog.py` (sheets Tables, Keys, Columns, Values,
Samples, Fill_in, Errors) plus the reviewed `fill_in_reviewed_*.csv`, placed in `data/table_catalog/` (never committed).
The generator never overwrites fields a person edited. Objects that fail to query (Errors sheet, e.g. views referencing
dropped columns) get `status: broken` and are excluded from search and run_sql until a later export reads them.

## 6. Known data facts

- ADRA: 6 tables (`adra_account_facts` 97 rows, transaction facts, account / legal entity / period /
  engagement dimensions). Composite keys; see `reference/semantic_pages/adra/joins.md`.
- Fynapse: `fact_fynapse_slr_journals`. **The entity values recently changed from UK03/UK06/UK07/UK13/UK14/UK17
  to 100** (being confirmed with the data team). Table pages must describe current values; no hardcoded entities.
- Fixed assets: source tables are loaded twice (for example 600 rows instead of 300). Not fixed.
  Agents must detect duplicate rows at the grain, warn, and only deduplicate on the business key if they say so.
- Entity key 9819 rows have no matching dimension (orphans).

## 7. API (new, v3)

`POST /v3/chat` request: `{conversation_id?, message, user_id (Entra object id), groups?}`
Response:
```json
{"conversation_id": "", "message_id": "", "status": "answered|partial|clarification|declined|failed",
 "answer": "", "how_calculated": "", "tables": [{"title": "", "columns": [], "rows": []}],
 "files": [{"name": "", "path": ""}], "suggestions": [""], "notices": [""]}
```
`POST /v3/chat/stream` (SSE) emits step events then the final payload; optional until the UI supports it.

## 8. Evaluation

- Question banks in `reference/question_bank/` (ADRA, Fynapse, close/recon) with expected values from Databricks.
- Score by code: numbers compared with tolerance. LLM judge only for wording.
- Categories: correct, partial, could-not-answer, wrong, error. Target: zero wrong.
- Consistency: sample asked 3 times must agree. Safety: out-of-domain table, PII, write attempts must be refused.
- The hold-out set is kept **outside** this repo and never shown to the agent being tuned.
- Fixes are generic: table pages, glossary, examples, prompts. No per-question code.

## 9. Monday (23 Nov) target: about 60%

Prompts 01-05 in `prompts/`: runtime, knowledge layer for ADRA / Fynapse / FA, data tools over MCP,
supervisor + catalog + SQL + knowledge agents, v3 API with aiops storage, and a first scorecard.
Later: analyst and action agents, workflows, summaries and 30-question limit, all 122 tables, summary agent, deploy, v2 removal.

## 10. Open items (do not block; use the default shown)

| Item | Default until confirmed |
|---|---|
| Group-to-role mapping looks shifted (Controller -> ar_reader, AR analyst -> gl_reader, Treasurer -> fa_reader, Fixed asset analyst -> cash_reader) | Keep the file as is; flag it in the report |
| Domains for ADRA and Fynapse | `recon` (ADRA) and `subledger` (Fynapse); only `finance_all` has them |
| PII columns | Person-name / email columns treated as PII; no role sees PII |
| 30-question rollover | New conversation seeded with the summary |
| Fynapse entity change | Use whatever values are in the table now |
