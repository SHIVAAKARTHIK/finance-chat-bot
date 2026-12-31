# The summary job

`python -m finchat_agents.summary.run` reads the measures in `finchat_knowledge/<industry>/summary_metrics.yaml` and writes cards about what
changed. The chat never uses that file. Reworked on 23 December 2026; tested with fake data only.

| Step | How | By |
|---|---|---|
| Periods | The newest two periods that have ended, per company. A period that has not ended is never compared | code |
| Ranking | How many times the change passes `min_abs`, together with the percentage. At most 2 cards about one company while others have something to show | code |
| One story, one card | The groups of one measure (each status, each source) share a card; the most important one leads | code |
| Reasons | Who or what moved the figure, from the `drivers` queries, with their share of the change | code |
| Big change without a reason query, or whose query finds nothing | The SQL agent looks for a cause with at most 2 queries | model |
| Card text | Only figures of that card; otherwise a plain text written by code | model, checked by code |
| Overview | Three to five sentences on top of each area. Only figures of its cards; otherwise plain text | model, checked by code |

The overview is one per area, not one for the whole company: a user sees only the areas of their role, and one text over all areas would
show the others. It is stored as a card with `card_type = 'highlight'` and `rank = 0`. **No table has to change.** The screen should show that
card on top of its area.

## Try it on Dev

```powershell
.venv\Scripts\python -m finchat_agents.summary.run --dry-run
```

It prints the cards and writes nothing. Check three cards by hand against Databricks, and read "Reasons that could not be read" at the end.

## Run it every day

Off by default. Do these first: the dry run looks right, the two tables exist (`finchat_agents/storage/summary_tables.sql`), and one run
by hand worked (`python -m finchat_agents.summary.run`). Then, in the YAML file of the instance or as app settings:

| Setting | Default | |
|---|---|---|
| `SUMMARY_SCHEDULE_ENABLED` | `false` | `true` = the app starts the job every day |
| `SUMMARY_SCHEDULE_TIME` | `07:00` | 24-hour time; keep the quotes in YAML. Choose a time after the nightly data load |
| `SUMMARY_SCHEDULE_TIMEZONE` | `Asia/Kolkata` | a time zone name |

- **On Azure App Service, turn on "Always On".** Without it Azure stops a quiet app, and the job starts only when somebody opens it.
- Several instances: one of them does the run. They agree through `finance_chat_summary_runs`.
- App down at that time: it runs as soon as the app is up again, the same day. So switching it on in the afternoon starts a run at once.
- A failed run is tried again after 30 minutes, at most three attempts a day. One that was cut off by a restart is tried again too.
- A partial run is not repeated that day: the areas that failed keep their older cards.
- To see if it worked: newest rows of `finance_chat_summary_runs` with `trigger_type = 'schedule'` (`status`, `error_message`), or
  "summary job" in the app log.
- An outside scheduler can be used instead (`python -m finchat_agents.summary.run --trigger schedule`). Use one of the two, not both.

## What the finance team must decide

- `min_abs` per measure: from which change they want to know. It also decides how measures compare with each other. Today's values (1 item,
  10 lines, 1,000 in the company's currency) are ours and probably too low for amounts.
- Which measures are missing. A new one is a few lines of YAML: `sql`, `unit`, `drivers`, `min_abs`. Payables, receivables, cash and ledger
  wait for the joins in `silver_joins_for_approval.md`.
- Payables and receivables hold only what is open today, with no history. A comparison with last month needs figures that were stored then.
- A month that has just ended has more open reconciliations than one that was closed weeks ago. Decide whether to compare it only some days
  after month end.

## Still open

