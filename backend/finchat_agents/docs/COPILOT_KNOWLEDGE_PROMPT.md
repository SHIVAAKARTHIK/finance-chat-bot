# Updating the knowledge with Copilot

How to turn reference answers (for example from Genie) into general improvements of the knowledge files, with Copilot.
The reference is evidence, not the truth. Genie is used only as a comparison; nothing from it becomes a product feature.

## How to use it

1. Open the repo in Copilot on the company laptop.
2. Paste **Prompt 1** and replace `<DOMAIN>` with `fa` (fixed assets), `recon` (ADRA) or `subledger` (Fynapse).
3. Paste the **input template**, once per question.
4. Paste **Prompt 2** to check what Copilot changed.
5. Read `git diff` yourself before copying anything anywhere. The repository is public: no company value may be pushed.

## Prompt 1: update the knowledge

```text
You are helping me improve the knowledge files of Finance Chat (a Python app, folder backend/finchat_pack_insurance/knowledge_base/).
Domain to work on now: <DOMAIN>  (fa = fixed assets, recon = ADRA reconciliation, subledger = Fynapse).

I will give you questions with a reference answer from another tool (Genie) and, if I have it, our bot's answer.
The reference is EVIDENCE, not the truth. Your job: find what our knowledge is missing so the bot answers this KIND of
question correctly, and fix it in a GENERAL way.

HARD RULES
1. Never write data values into any file: no company codes, company or person names, account numbers, amounts, dates,
   periods, IDs, row counts, or figures from the answers. Write definitions and rules only.
2. Never write logic for one question. Every change must help every question of that kind. Do not paste the question text
   as an example; write a general question of the same kind.
3. Never copy the reference SQL as it is. Check table and column names against knowledge_base/tables/*.md, use full names
   (lakehouse_mvpai.<schema>.<table>), remove literal company or period filters, and use only the approved joins.
4. Edit only files under backend/finchat_pack_insurance/knowledge_base/ (and tests for them). Do not change any .py file, .env,
   finchat_pack_insurance/rbac.yaml, guardrails, or summary files. Do not run finchat_agents/knowledge/generator.py.
5. Do not mention Genie, the other tool, or any document name inside the knowledge files. Write business meaning only.
6. Do not commit, push, or change branches.
7. If the reference conflicts with our existing rules, or you are unsure of a business definition, do NOT change the
   knowledge for it. List it under "Needs business confirmation".

HOW TO WORK, per question
A. Read the reference answer and SQL. Say in one line what the business is really asking.
B. Search the existing knowledge first (tables, concepts/<area>.yaml, domains/<area>.md, glossary.md, examples.yaml).
C. Name the gap, then fix it in the matching place:

| Gap | Where to fix |
| The bot picked the wrong table or did not find it | the table page (purpose, synonyms, notes) and the concept's table in concepts/<area>.yaml |
| A business word is not understood | synonyms of a measure, state or field in concepts/<area>.yaml (glossary.md only for areas without a concepts file) |
| A figure is calculated differently | the measure expression and its "within" in concepts/<area>.yaml |
| A status or condition (open, overdue, pending) | the state condition in concepts/<area>.yaml |
| A column's meaning or unit is unclear | the Columns table of the table page (Meaning, Also called) |
| Two tables must be joined | knowledge_base/joins_proposed.yaml only (status proposed) plus a relation in concepts/<area>.yaml. Never edit joins.yaml |
| A rule for the whole area | knowledge_base/domains/<area>.md, short |
| A good query pattern | knowledge_base/examples.yaml (verified: false, no company or period literals) |

D. Make the smallest edit. Do not add text that is already there.

FORMAT RULES
- Concepts YAML: keep the existing structure (concepts, states, measures, fields, relations). Every column you name must
  exist in the table page.
- Each knowledge_base/domains/*.md file must stay under 4,000 characters and contain no thousands separators, $ amounts,
  dates like 2026-11-30, or "N rows". fa.md is almost full: shorten it instead of adding.
- Table pages: keep the front matter; if you change a field, make sure it is listed under "reviewed" (or reviewed: true).
- Examples: fields id, question, tables, verified (false), notes, sql. One read-only SELECT.

WHEN ALL QUESTIONS ARE DONE
1. From the backend folder run:  python -m finchat_agents.knowledge.loader --write-index
2. Run the tests:  .venv\Scripts\python -m pytest finchat_agents\tests -q -p no:cacheprovider
   Fix any failure caused by your edits.

FINAL REPORT (short, plain English)
- Files changed, and for each file: what you changed and why (refer to questions by id only).
- Tests run and the result.
- Needs business confirmation: list.
- Conflicts between the reference and our rules: list.
- Assumptions you made.
- Confirm that no company code, name, amount or date was added.
```

## Input template (one per question)

```text
Question id: Q1
Question: <the question as users type it>
Reference answer (text): <answer from Genie>
Reference SQL: <SQL from Genie>
Our bot's answer (optional): <what our chat said>
Our bot's SQL (optional): <from the logs>
What looked wrong (optional): <for example wrong table, missing meaning, wrong total>
```

## Prompt 2: review what Copilot changed

```text
Review my uncommitted changes in backend/finchat_agents/knowledge. List every added line that contains a company code or
name, person name, account number, amount, date, period, row count, the word Genie, or logic for one specific question.
Also check that no domains/*.md file is over 4,000 characters, that joins.yaml is unchanged, and that every column named
in concepts/*.yaml exists in its table page. Show the problem lines and fix them, then rerun the tests.
```

## Before anything is copied or pushed

- Read `git diff`. Company codes, names or figures in it mean something went wrong.
- Business definitions Copilot is unsure of need confirmation from the business team.
- Ask Claude Code to run the scan for secrets and company data before a push.
