# Silver joins for approval

Needed when `GOLD_REQUIRED=false`, which is what production will use (decided 23 December 2026). **Nothing here is active yet.** The assistant only uses a join after it is in `joins.yaml` with
`status: approved`. A wrong join gives wrong totals without any error, so someone who knows the data must approve each one.

| # | Area | From | To | Key | What it is for | How sure am I |
|---|---|---|---|---|---|---|
| 1 | AP | `fact_vendor_invoice_lines` | `fact_vendor_invoice_headers` | DATA_AREA_ID, HEADER_REFERENCE | Unposted supplier invoices with their lines | High: both pages name this key as the invoice |
| 2 | Cash, GL | `fact_ledger_journal_lines` | `fact_ledger_journal_headers` | DATA_AREA_ID, JOURNAL_BATCH_NUMBER | Journal lines with their batch (name, status) | High: the same key is already approved for invoice journals |
| 3 | Cash, GL | `fact_kpmg_general_journal_account_entries` | `dim_main_accounts` | MAIN_ACCOUNT = MAIN_ACCOUNT_ID | Ledger entries by account name, type or category | Medium: wrong if an account number is in more than one chart of accounts |
| 4 | AR | `fact_cust_trans_opens` | `fact_cust_transactions` | DATA_AREA_ID = dataAreaId, REF_REC_ID = SysRecId | Open customer items with invoice number and date | Medium: one side is text, the other a number |
| 5 | AR | `fact_cust_transactions` | `fact_cust_table_bi_entities` | dataAreaId = DATA_AREA_ID, AccountNum = ACCOUNT_NUM | Customer transactions by customer | High: the same key is already approved for open items |

## Check each one first

Run in a Databricks SQL editor (read only). Put your catalog in place of `<catalog>`.

| Result | Must be |
|---|---|
| `duplicate_keys` | **0**. Anything else multiplies amounts: do not approve |
| `rows_without_match` | 0 or small, and you can explain why |
| `rows_from` | above 0. An empty table proves nothing |

### 1. Unposted supplier invoices with their lines

```sql
SELECT (SELECT COUNT(*) FROM <catalog>.silver.fact_vendor_invoice_lines) AS rows_from,
       (SELECT COUNT(*) FROM <catalog>.silver.fact_vendor_invoice_lines a WHERE NOT EXISTS
          (SELECT 1 FROM <catalog>.silver.fact_vendor_invoice_headers b WHERE a.DATA_AREA_ID = b.DATA_AREA_ID AND a.HEADER_REFERENCE = b.HEADER_REFERENCE)) AS rows_without_match,
       (SELECT COUNT(*) FROM (SELECT DATA_AREA_ID, HEADER_REFERENCE FROM <catalog>.silver.fact_vendor_invoice_headers
          GROUP BY DATA_AREA_ID, HEADER_REFERENCE HAVING COUNT(*) > 1)) AS duplicate_keys
```

### 2. Journal lines with their batch (name, status)

```sql
SELECT (SELECT COUNT(*) FROM <catalog>.silver.fact_ledger_journal_lines) AS rows_from,
       (SELECT COUNT(*) FROM <catalog>.silver.fact_ledger_journal_lines a WHERE NOT EXISTS
          (SELECT 1 FROM <catalog>.silver.fact_ledger_journal_headers b WHERE a.DATA_AREA_ID = b.DATA_AREA_ID AND a.JOURNAL_BATCH_NUMBER = b.JOURNAL_BATCH_NUMBER)) AS rows_without_match,
       (SELECT COUNT(*) FROM (SELECT DATA_AREA_ID, JOURNAL_BATCH_NUMBER FROM <catalog>.silver.fact_ledger_journal_headers
          GROUP BY DATA_AREA_ID, JOURNAL_BATCH_NUMBER HAVING COUNT(*) > 1)) AS duplicate_keys
```

### 3. Ledger entries by account name, type or category

```sql
SELECT (SELECT COUNT(*) FROM <catalog>.silver.fact_kpmg_general_journal_account_entries) AS rows_from,
       (SELECT COUNT(*) FROM <catalog>.silver.fact_kpmg_general_journal_account_entries a WHERE NOT EXISTS
          (SELECT 1 FROM <catalog>.silver.dim_main_accounts b WHERE a.MAIN_ACCOUNT = b.MAIN_ACCOUNT_ID)) AS rows_without_match,
       (SELECT COUNT(*) FROM (SELECT MAIN_ACCOUNT_ID FROM <catalog>.silver.dim_main_accounts
          GROUP BY MAIN_ACCOUNT_ID HAVING COUNT(*) > 1)) AS duplicate_keys
```

### 4. Open customer items with invoice number and date

```sql
SELECT (SELECT COUNT(*) FROM <catalog>.silver.fact_cust_trans_opens) AS rows_from,
       (SELECT COUNT(*) FROM <catalog>.silver.fact_cust_trans_opens a WHERE NOT EXISTS
          (SELECT 1 FROM <catalog>.silver.fact_cust_transactions b WHERE a.DATA_AREA_ID = b.dataAreaId AND a.REF_REC_ID = b.SysRecId)) AS rows_without_match,
       (SELECT COUNT(*) FROM (SELECT dataAreaId, SysRecId FROM <catalog>.silver.fact_cust_transactions
          GROUP BY dataAreaId, SysRecId HAVING COUNT(*) > 1)) AS duplicate_keys
```

### 5. Customer transactions by customer

```sql
SELECT (SELECT COUNT(*) FROM <catalog>.silver.fact_cust_transactions) AS rows_from,
       (SELECT COUNT(*) FROM <catalog>.silver.fact_cust_transactions a WHERE NOT EXISTS
          (SELECT 1 FROM <catalog>.silver.fact_cust_table_bi_entities b WHERE a.dataAreaId = b.DATA_AREA_ID AND a.AccountNum = b.ACCOUNT_NUM)) AS rows_without_match,
       (SELECT COUNT(*) FROM (SELECT DATA_AREA_ID, ACCOUNT_NUM FROM <catalog>.silver.fact_cust_table_bi_entities
          GROUP BY DATA_AREA_ID, ACCOUNT_NUM HAVING COUNT(*) > 1)) AS duplicate_keys
```

## Ready to paste into `joins.yaml`

Only the ones that passed. Then run `python -m finchat_agents.knowledge.loader`, which checks them.

```yaml
  - id: supplier_invoice_line_to_header
    from: silver.fact_vendor_invoice_lines
    to: silver.fact_vendor_invoice_headers
    keys: [[DATA_AREA_ID, DATA_AREA_ID], [HEADER_REFERENCE, HEADER_REFERENCE]]
    cardinality: many_to_one
    status: approved

  - id: ledger_journal_line_to_header
    from: silver.fact_ledger_journal_lines
    to: silver.fact_ledger_journal_headers
    keys: [[DATA_AREA_ID, DATA_AREA_ID], [JOURNAL_BATCH_NUMBER, JOURNAL_BATCH_NUMBER]]
    cardinality: many_to_one
    status: approved

  - id: ledger_entry_to_main_account
    from: silver.fact_kpmg_general_journal_account_entries
    to: silver.dim_main_accounts
    keys: [[MAIN_ACCOUNT, MAIN_ACCOUNT_ID]]
    cardinality: many_to_one
    status: approved

  - id: open_receivable_to_customer_transaction
    from: silver.fact_cust_trans_opens
    to: silver.fact_cust_transactions
    keys: [[DATA_AREA_ID, dataAreaId], [REF_REC_ID, SysRecId]]
    cardinality: many_to_one
    status: approved

  - id: customer_transaction_to_customer
    from: silver.fact_cust_transactions
    to: silver.fact_cust_table_bi_entities
    keys: [[dataAreaId, DATA_AREA_ID], [AccountNum, ACCOUNT_NUM]]
    cardinality: many_to_one
    status: approved

```

## Do not join these

| Tables | Why |
|---|---|
| Invoice headers with invoice journals | Two separate sources of invoices: add them up side by side, never join |
| Open supplier items with invoice headers | The headers are only unposted invoices, so they do not match. Open invoices come from the open items table alone |
| Ledger entries with ledger journal lines | Several rows on both sides per voucher: amounts multiply. Total each side first |
| Asset journal with assets or asset transactions | The asset number is inside a text column, so a plain key does not work. The fixed asset rules say how to do it |
| Bank accounts with ledger entries | The main account is inside a JSON column. The cash rules say how to do it |
| Cash discounts with customer items | Only the company matches: every discount would join to every item |

## A question for the business

AP: for open and overdue supplier invoices with gold off, is `fact_kpmg_vend_payment_bi_vend_trans_open` alone the right source? The AP
rules say so. If yes, these questions can use the fast path again.
