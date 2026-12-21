---
name: adra_period_dimensions
schema: silver
layer: silver
domain: recon
type: dim
status: active
purpose: 'ADRA fiscal periods per legal entity: period label (e.g. ''Feb 25''), fiscal year, start and end dates and status.
  Use it to turn the period a user names into PERIOD_KEY values.'
grain: one row per period per legal entity (PERIOD_KEY, ENGAGEMENT_KEY, LEGAL_ENTITY_KEY)
primary_key:
- PERIOD_KEY
- ENGAGEMENT_KEY
- LEGAL_ENTITY_KEY
entity_column: LEGAL_ENTITY_KEY
period_columns:
- PERIOD_NAME
- PERIOD_END
pii_columns:
- MDP_CREATED_BY
- MDP_MODIFIED_BY
synonyms:
- period
- periods
- fiscal period
- month
- month end
- period status
- fiscal year
- latest period
known_issues:
- code: all_string_columns
  note: Every column is stored as STRING. Cast PERIOD_START / PERIOD_END to DATE before comparing.
reviewed: true
proposed_fields: []
---

# adra_period_dimensions

ADRA fiscal periods per legal entity: period label (e.g. 'Feb 25'), fiscal year, start and end dates and status.
Use it to turn the period a user names into PERIOD_KEY values.

> Period labels are 'Mon YY' ('Feb 25' = February 2025, 'Oct 26' = October 2026). Each entity has its own periods,
> so always join with the full key (PERIOD_KEY, ENGAGEMENT_KEY, LEGAL_ENTITY_KEY).

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `PERIOD_KEY` | string | Period key (join with ENGAGEMENT_KEY and LEGAL_ENTITY_KEY). |  | `trim(PERIOD_KEY)` |
| `ENGAGEMENT_KEY` | string | Engagement key. |  | `trim(ENGAGEMENT_KEY)` |
| `LEGAL_ENTITY_KEY` | string | Legal entity key. |  | `trim(LEGAL_ENTITY_KEY)` |
| `PERIOD_NAME` | string | Period label as users say it, 'Mon YY'. | period, month, period name | `trim(PERIOD_NAME)` |
| `PERIOD` | string | Period end date followed by the label, e.g. '2025-02-28 Feb 25'. Filter on PERIOD_NAME instead. | period label with date | `trim(PERIOD)` |
| `FISCAL_YEAR_NAME` | string | Fiscal year label. | fiscal year | `trim(FISCAL_YEAR_NAME)` |
| `PERIOD_START` | date | First day of the period. | period start | `TRY_CAST(PERIOD_START AS DATE)` |
| `PERIOD_END` | date | Last day of the period (use for "latest period"). | period end, month end | `TRY_CAST(PERIOD_END AS DATE)` |
| `PERIOD_STATUS` | string | Period status. | period status, open period, closed period | `trim(PERIOD_STATUS)` |
| `FISCAL_YEAR_START` | string |  |  | `FISCAL_YEAR_START` |
| `FISCAL_YEAR_END` | string |  |  | `FISCAL_YEAR_END` |
| `PERIOD_SEQUENCE` | string |  |  | `PERIOD_SEQUENCE` |
| `PERIOD_FREQUENCY` | string |  |  | `PERIOD_FREQUENCY` |
| `PERIOD_CREATED_DATE` | string |  |  | `PERIOD_CREATED_DATE` |
| `FISCAL_YEAR_PERIOD_ID` | string |  |  | `FISCAL_YEAR_PERIOD_ID` |
| `FISCAL_YEAR_PERIOD_GUID` | string |  |  | `FISCAL_YEAR_PERIOD_GUID` |
| `SOURCE_FILE_NAME` | string |  |  | `SOURCE_FILE_NAME` |
| `HASH_KEY` | string |  |  | `HASH_KEY` |
| `MDP_CREATED_BY` | string |  |  | `MDP_CREATED_BY` |
| `MDP_CREATED_DATE` | timestamp |  |  | `MDP_CREATED_DATE` |
| `MDP_MODIFIED_BY` | string |  |  | `MDP_MODIFIED_BY` |
| `MDP_MODIFIED_DATE` | timestamp |  |  | `MDP_MODIFIED_DATE` |

## Joins (approved, use the full key)

| Join | To table | Cardinality |
|---|---|---|
| `account_fact_to_period` | `adra_account_facts` | many-to-one (from the fact) |
| `transaction_fact_to_period` | `adra_transaction_facts` | many-to-one (from the fact) |

## Notes

- "Latest period" for an entity = the period with the greatest PERIOD_END that has fact rows for that entity.
- If the requested period has no fact rows, say so and name the periods that do have data; do not fall back silently.
- Comparing with a previous period needs fact rows for both periods; if one is missing, say the comparison cannot be made.
