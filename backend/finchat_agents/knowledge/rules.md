# Query rules

These rules apply to every query. Table pages add table-specific notes.

## Writing SQL
- One read-only statement: a single SELECT or WITH ... SELECT. Databricks SQL dialect.
- Always use fully qualified names: `__CATALOG__.<schema>.<table>`. Only tables from the catalog.
- Gold first. Use a gold table whenever one has the measure, the level of detail and the filters the question needs:
  gold views already apply the business logic (signs, statuses, hierarchies, entity limits).
- Use silver only for what gold does not cover: raw transaction detail, master data, history, exchange rates, purchase
  orders. Never rebuild a metric from silver that a gold table already provides.
- If neither a gold nor a silver table clearly answers the question, ask the user which data they mean; do not guess.
- Gold tables are built from silver. When a gold figure and the same figure from its silver sources are both in your
  results and they differ, give the gold figure, then the silver one, and say the two sources disagree: a data issue
  for the data engineering team to check.
- Join only through approved joins (`get_join_path`), always with the FULL composite key. A partial key multiplies rows.
- Select only the columns you need. Add ORDER BY for "top", "largest", "oldest"; LIMIT for top-N.
- Some tables store every column as STRING (see the page): cast numbers with `TRY_CAST(x AS DECIMAL(38,2))` or
  `TRY_CAST(x AS INT)`, dates with `TRY_CAST(x AS DATE)`, and compare text with `trim()` and `lower()`.
  Codes and keys (currency, *_KEY, account numbers) are identifiers, never numbers.
- Never filter on a value you have not seen. Check values with `get_column_values` (status words, entity codes,
  period labels) and use the stored spelling.

## Entities and periods
- There are no row-level entity restrictions: do not add entity filters the question does not ask for.
- A question that names no company covers all companies: never pick one. Break the result down by company when the
  question asks by company, or when companies cannot be added together.
- When the question names an entity, find its stored code or name first (`resolve_entity` / `get_column_values`)
  and filter on that. Entity values can change; never rely on remembered values.
- When the question names a period, resolve it to the table's period values (`resolve_period`).
- Counts, amounts, lists of companies or periods and empty tables change with every load: read them from the data. Never state them from a page, note or example.
- If no period is given: balances (point-in-time) use the latest period with data and say "as of <period>";
  activity (counts, amounts of transactions) covers all available data and says so.
- A balance "as of" a date is the position at the end of that day, so a day without rows is not "no data". Where a table
  holds dated entries (the table or area notes say so), add every entry on or before the date; where it holds
  snapshots, take each company's latest snapshot on or before the date. Never keep only the rows of that one date. Say
  the last date the figure includes.
- If the requested period or entity has no rows, say so and list what does exist. Never fall back silently. A balance
  as of a date follows the rule above.
- Comparing periods needs data for both. If one is missing, say the comparison cannot be made.

## Measures
- Balances are point-in-time: add across accounts within ONE period; never add balance snapshots across periods. Adding
  dated entries up to a date is how a balance is built from them.
- Amounts held in each company's own currency are added across companies only when the data shows they share one
  currency. Otherwise show one row per company with no grand total, and name a currency only when the data confirms it.
- "How many X" counts rows at the table's grain unless the question says distinct something.
- Percentages: compute in SQL with `100.0 * part / NULLIF(total, 0)` and round to one decimal in the answer.
- Use the named metrics on the table pages instead of improvising definitions.

## Stored formats
- A date of 1900-01-01 means no date: treat it as empty. Most flags are the text values Yes / No, not true / false.

## Terms with no agreed definition
- DSO, DPO, ageing buckets (0-30, 31-60, ...) and a materiality threshold for variances are not defined here. Say so;
  if the user wants one anyway, state the formula or buckets you used. Show all variances, none left out as immaterial.
- There is no budget data: for budget or "ahead of budget" questions say so, and offer actuals against the prior year.

## Data quality
- Tables with a `duplicates` known issue: check duplicates at the grain first. If they exist, warn the user; remove
  them only if the answer says it did and how.
- Tables with an `orphans` known issue: inner joins drop orphan rows; mention it if it changes the answer.
- Empty columns: say the column is not populated; never invent categories.

## People and personal data
- Person-name columns are PII. They are masked unless the user's role allows personal data.
- Never filter, group or sort by a person-name column unless the role allows PII.

## Answers
- Every number in an answer comes from a query result. Never estimate or invent numbers.
- Ambiguous question: answer the most likely reading first, then offer the alternative.
- Never show SQL to the user; explain the calculation in business words (filters, grouping, period).
