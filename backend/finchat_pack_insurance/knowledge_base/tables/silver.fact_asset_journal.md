---
name: fact_asset_journal
schema: silver
layer: silver
domain: fa
type: table
status: active
purpose: Fixed asset journal lines (acquisition, depreciation and disposal) with posting and approval status. Use for
  depreciation and disposal statuses, counts, lists, sale value and monthly amounts.
grain: one row per HASH_KEY (one fixed asset journal line)
primary_key:
- HASH_KEY
entity_column: DATA_AREA_ID
period_columns:
- TRANS_DATE
pii_columns:
- MDP_CREATED_BY
- MDP_MODIFIED_BY
synonyms:
- depreciation status
- depreciation workflow
- disposals
- disposed assets
- asset sales
- scrapped assets
- retirements
built_from: []
known_issues: []
proposed_fields:
- grain
- primary_key
reviewed:
- purpose
- synonyms
---

# fact_asset_journal

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `DATA_AREA_ID` | string | Company (data area). | company | `DATA_AREA_ID` |
| `JOURNAL_BATCH_NUMBER` | string |  |  | `JOURNAL_BATCH_NUMBER` |
| `LINE_NUMBER` | string |  |  | `LINE_NUMBER` |
| `ACCOUNT_DISPLAY_VALUE` | string | Asset number, with backslashes to remove before joining. | asset number | `ACCOUNT_DISPLAY_VALUE` |
| `ACCOUNT_TYPE` | string |  |  | `ACCOUNT_TYPE` |
| `BOOK_ID` | string | Depreciation book. |  | `BOOK_ID` |
| `CONSUMPTION_UNITS` | string |  |  | `CONSUMPTION_UNITS` |
| `CREDIT_AMOUNT` | string | Credit amount (text: cast to decimal). |  | `CREDIT_AMOUNT` |
| `CREDIT_AMOUNT_REPORTING_CURRENCY` | string |  |  | `CREDIT_AMOUNT_REPORTING_CURRENCY` |
| `CURRENCY_CODE` | string | Currency of the line. | currency | `CURRENCY_CODE` |
| `DEBIT_AMOUNT` | string | Debit amount (text: cast to decimal). |  | `DEBIT_AMOUNT` |
| `DEBIT_AMOUNT_REPORTING_CURRENCY` | string |  |  | `DEBIT_AMOUNT_REPORTING_CURRENCY` |
| `DEFAULT_DIMENSION_DISPLAY_VALUE` | string |  |  | `DEFAULT_DIMENSION_DISPLAY_VALUE` |
| `DESCRIPTION` | string |  |  | `DESCRIPTION` |
| `EXCHANGE_RATE` | string |  |  | `EXCHANGE_RATE` |
| `EXCHANGE_RATE_SECONDARY` | string |  |  | `EXCHANGE_RATE_SECONDARY` |
| `IS_POSTED` | string | Yes or No: posted to the ledger. | posted | `IS_POSTED` |
| `JOURNAL_NAME_ID` | string |  |  | `JOURNAL_NAME_ID` |
| `OFFSET_ACCOUNT_DISPLAY_VALUE` | string |  |  | `OFFSET_ACCOUNT_DISPLAY_VALUE` |
| `OFFSET_ACCOUNT_TYPE` | string |  |  | `OFFSET_ACCOUNT_TYPE` |
| `POSTING_LAYER` | string |  |  | `POSTING_LAYER` |
| `REPORTING_CURRENCY_EXCHANGE_RATE` | string |  |  | `REPORTING_CURRENCY_EXCHANGE_RATE` |
| `REPORTING_CURRENCY_EXCHANGE_RATE_SECONDARY` | string |  |  | `REPORTING_CURRENCY_EXCHANGE_RATE_SECONDARY` |
| `JOURNAL_TEXT` | string |  |  | `JOURNAL_TEXT` |
| `TRANSACTION_TYPE` | string | Acquisition, Depreciation, DisposalSale or DisposalScrap. | disposal type | `TRANSACTION_TYPE` |
| `TRANS_DATE` | string | Journal date as text; month = substr(TRANS_DATE, 1, 7). | journal date | `TRANS_DATE` |
| `VOUCHER` | string |  |  | `VOUCHER` |
| `WORKFLOW_APPROVAL_STATUS` | string | NotSubmitted, PendingApproval or Approved. | approval status | `WORKFLOW_APPROVAL_STATUS` |
| `SOURCE_FILE_NAME` | string |  |  | `SOURCE_FILE_NAME` |
| `HASH_KEY` | string |  |  | `HASH_KEY` |
| `MDP_CREATED_BY` | string |  |  | `MDP_CREATED_BY` |
| `MDP_CREATED_DATE` | timestamp |  |  | `MDP_CREATED_DATE` |
| `MDP_MODIFIED_BY` | string |  |  | `MDP_MODIFIED_BY` |
| `MDP_MODIFIED_DATE` | timestamp |  |  | `MDP_MODIFIED_DATE` |

## Empty columns

Empty in every row: `DEFAULT_DIMENSION_DISPLAY_VALUE`. Do not filter or group on them.

## Notes

- Status of a line: not posted and NotSubmitted = Scheduled; not posted and PendingApproval = Pending Approval; not posted
  and Approved = Not Posted; posted and Approved = Posted (a disposal in this state is Completed).
- Companies reuse asset numbers: always keep DATA_AREA_ID in counts and joins.
- To the asset: REPLACE(ACCOUNT_DISPLAY_VALUE, '\\', '') = FIXED_ASSET_NUMBER within the same company.
- Sale value = debit plus credit of DisposalSale lines.
