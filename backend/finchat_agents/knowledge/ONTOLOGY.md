# Ontology map

Generated from `knowledge/ontology/` by `python -m finchat_agents.knowledge.loader --write-index`. Do not edit by hand.

## ap

```mermaid
flowchart LR
  supplier_invoice["supplier invoice"]
  invoice_journal["vendor invoice journal"]
  invoice_journal_line["vendor invoice journal line"]
  purchase_order["purchase order"]
  purchase_order_line["purchase order line"]
  invoice_journal -->|"contains invoice lines"| invoice_journal_line
  purchase_order -->|"has order lines"| purchase_order_line
```

### supplier invoice

A supplier invoice from header-based or journal-based entry, with its payment status.

Held in `gold.fact_ap_invoices`.
Also called: accounts payable, payables, vendor invoice, ap invoice, invoices payable.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| State | outstanding invoices | Not paid. | `STATUS <> 'Paid'` |
| State | paid invoices | Paid. | `STATUS = 'Paid'` |
| State | invoices pending approval | Waiting for approval. | `STATUS = 'Pending Approval'` |
| State | invoices ready for payment | Approved and posted, with an open vendor transaction. | `STATUS = 'Ready For Payment'` |
| Measure | payable amount | Invoice amount. It is a net line amount for header invoices and a credit amount for journal invoices. | `SUM(TRY_CAST(AMOUNT AS DECIMAL(38,2)))` |
| Measure | number of supplier invoices | One row per invoice source record. | `COUNT(*)` |
| Field | supplier | The supplier's name. | `SUPPLIER` |
| Field | invoice ageing | Days since the invoice date, not days overdue. | `AGE`, `INVOICE_DATE` |
| Field | invoice due date | Text timestamp: cast the first ten characters to a date. | `DUE_DATE` |
| Field | invoice status | Assigned by the view from approval, posting and open transactions. | `STATUS`, `SOURCE_TYPE` |
| Field | invoice category | Filled for header invoices only. | `CATEGORY` |

### vendor invoice journal

A batch of journal-based vendor invoices with its approval and posting status.

Held in `silver.fact_vendor_invoice_journal_headers`.
Also called: invoice journal, invoice batch.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| State | posted invoice journals | Posted to the ledger. | `IS_POSTED = 'Yes'` |
| State | rejected invoice journals | Rejected in the approval workflow. | `WORKFLOW_APPROVAL_STATUS = 'Rejected'` |
| Field | invoice workflow status | Where the batch is in approval. | `WORKFLOW_APPROVAL_STATUS` |

### vendor invoice journal line

One line of a vendor invoice journal.

Held in `silver.fact_vendor_invoice_journal_lines`.
Also called: invoice journal line.

### purchase order

An order placed with a vendor. Its order status and its approval status are different things.

Held in `silver.fact_purchase_order_headers`.
Also called: purchase orders, procurement order.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| State | open purchase orders | Not yet invoiced. | `PURCHASE_ORDER_STATUS = 'Backorder'` |
| State | invoiced purchase orders | Invoiced. | `PURCHASE_ORDER_STATUS = 'Invoiced'` |
| State | approved purchase orders | Approval status Approved. Confirmed is a separate approval status; say which was counted. | `DOCUMENT_APPROVAL_STATUS = 'Approved'` |
| Measure | number of purchase orders | Distinct orders per company. | `COUNT(DISTINCT struct(DATA_AREA_ID, PURCHASE_ORDER_NUMBER))` |
| Field | order vendor | Vendor account on the order. | `ORDER_VENDOR_ACCOUNT_NUMBER` |
| Field | delivery dates | Text timestamps: cast before comparing. | `REQUESTED_DELIVERY_DATE`, `CONFIRMED_DELIVERY_DATE` |

### purchase order line

One line of a purchase order. The line amount is the order value; the purchase price is per unit.

Held in `silver.fact_purchase_order_lines`.
Also called: order line, po line.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| Measure | purchase order value | Total line value. | `SUM(TRY_CAST(LINE_AMOUNT AS DECIMAL(38,2)))` |
| Field | procurement category | Use this rather than item numbers. | `PROCUREMENT_PRODUCT_CATEGORY_NAME` |
| Field | fixed asset purchase | Lines with an asset number buy fixed assets. | `FIXED_ASSET_NUMBER`, `FIXED_ASSET_GROUP_ID`, `IS_NEW_FIXED_ASSET` |

## ar

```mermaid
flowchart LR
  open_receivable["open customer transaction"]
  overdue_receivable["overdue receivable"]
  due_soon_receivable["receivable due soon"]
  early_payment_discount["early payment discount"]
  customer["customer"]
  open_receivable -->|"is owed by a customer"| customer
```

### open customer transaction

A customer amount that is still open. All open items are the receivables; overdue ones are a part of them.

Held in `silver.fact_cust_trans_opens`.
Also called: accounts receivable, open receivables, receivables.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| State | past due receivables | Due date before today. | `TRY_CAST(SUBSTRING(DUE_DATE, 1, 10) AS DATE) < CURRENT_DATE()` |
| State | receivables due within seven days | Due in one to seven days. Items due today are neither overdue nor due soon. | `DATEDIFF(TRY_CAST(SUBSTRING(DUE_DATE, 1, 10) AS DATE), CURRENT_DATE()) BETWEEN 1 AND 7` |
| Measure | open receivable amount | All open customer amounts. | `SUM(TRY_CAST(AMOUNT_CUR AS DECIMAL(38,2)))` |

### overdue receivable

An open receivable past its due date, as the collections view lists it. It changes daily.

Held in `gold.managed_coll_overdue`.
Also called: overdue receivables, overdue customer invoices, collections.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| Measure | overdue amount | Amount past due. | `SUM(TRY_CAST(AMOUNT AS DECIMAL(38,2)))` |
| Measure | overdue invoice count | Overdue items. | `COUNT(*)` |
| Field | overdue ageing | Text such as days overdue; extract the number before calculating. | `AGING`, `DUE_DATE` |
| Field | collection action | The collection step. | `ACTION` |
| Field | overdue customer | Customer name; can be empty when the account has no name record. | `CUSTOMER`, `REFERENCE` |

### receivable due soon

An open receivable due in one to seven days.

Held in `gold.managed_coll_due_soon_accounts`.
Also called: due soon, due soon accounts, upcoming payments.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| Measure | due soon amount | Amount falling due soon. | `SUM(TRY_CAST(Amount AS DECIMAL(38,2)))` |

### early payment discount

A receivable that can take a discount for paying early.

Held in `gold.managed_coll_early_payment_discounts`.
Also called: early payment discounts, cash discount opportunity.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| Measure | discount opportunity count | Items that can take a discount. | `COUNT(*)` |

### customer

A customer account and its name.

Held in `silver.fact_cust_table_bi_entities`.
Also called: client, customer account.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| Field | customer name | The party name for an account. | `PARTY`, `ACCOUNT_NUM` |

## cash

```mermaid
flowchart LR
  cash_summary["cash summary"]
  liquid_asset["liquid asset"]
  bank_cash["cash by bank account"]
  bank_account["bank account"]
  cash_reconciliation["cash reconciliation"]
  bank_cash -->|"is held in a bank account"| bank_account
```

### cash summary

Ready-made cash figures per company, one figure per row. It has no date and can differ from actual cash in the ledger.

Held in `gold.mc_kpi`.
Also called: cash position, cash balance, treasury summary, cash on hand.

### liquid asset

A liquid asset of a company by account.

Held in `gold.mc_liquidity`.
Also called: liquidity, liquid assets, short term investments.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| Measure | liquid asset value | Value of liquid assets; check for repeated rows first. | `SUM(VALUE)` |
| Field | liquid asset category | Type of liquid asset. | `CATEGORY`, `ASSET` |

### cash by bank account

Cash balance of each bank account.

Held in `gold.mc_actual_cash_balance_by_bank_ac`.
Also called: bank account balance, bank balances, cash per bank.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| Measure | bank account cash | Balance of bank accounts. | `SUM(TRY_CAST(BALANCE AS DECIMAL(38,2)))` |

### bank account

The master record of a company bank account.

Held in `silver.dim_bank_account_table_bi_entities`.
Also called: bank accounts, bank master data.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| Field | bank account details | Name, currency and status. | `ACCOUNT_ID`, `NAME`, `CURRENCY_CODE`, `BANK_ACCOUNT_STATUS` |

### cash reconciliation

Cash in the subledger compared with the general ledger by company, month and cash account.

Held in `gold.vw_cash_reconciliation`.
Also called: cash recon, subledger cash reconciliation.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| State | unmatched cash lines | Every status but Matched. It includes ledger activity with no subledger counterpart, which is not an error. | `RECON_STATUS <> 'Matched'` |
| State | missing in subledger | The ledger has the subledger journal but the subledger does not. These are real breaks. | `RECON_STATUS = 'GL Fynapse only - missing in SLR'` |
| State | matched cash lines | Subledger and ledger agree. | `RECON_STATUS = 'Matched'` |
| State | ledger only activity | Ledger activity that never has a subledger counterpart. Not a break. | `RECON_STATUS = 'GL non-Fynapse activity'` |
| Measure | cash variance | Subledger amount minus the subledger-originated ledger amount. | `SUM(SLR_VS_GL_VARIANCE)` |
| Measure | subledger cash amount | Cash according to the subledger. | `SUM(SLR_AMOUNT)` |
| Measure | ledger cash amount | Cash according to the ledger, from all journals. | `SUM(GL_TOTAL_AMOUNT)` |

## fa

```mermaid
flowchart LR
  fixed_asset["fixed asset"]
  asset_book["asset book"]
  asset_record["asset master record"]
  asset_transaction["asset transaction"]
  asset_journal["asset journal line"]
  depreciation_month["monthly depreciation"]
  disposal["asset disposal"]
  fixed_asset -->|"has asset books"| asset_book
  asset_book -->|"values an asset"| asset_record
  asset_book -->|"has transactions"| asset_transaction
  asset_transaction -->|"is for an asset"| asset_record
  asset_journal -->|"books against an asset"| asset_record
  disposal -->|"removes an asset"| fixed_asset
```

### fixed asset

A current fixed asset (its asset book is open). The register is the source for counts, cost and book value.

Held in `gold.fa_asset_register`.
Also called: asset, asset register, current asset register.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| Measure | asset count | Current assets, one row each. | `COUNT(*)` |
| Measure | invested capital | Acquisition cost of current assets. Cost is not book value. | `SUM(COST)` |
| Measure | NBV | Cost less accumulated depreciation. | `SUM(NBV)` |
| Measure | accumulated depreciation | Depreciation to date, stored negative and shown as a positive amount. | `-SUM(CUMULATIVE_DEPRECIATION)` |
| Field | asset category | The fixed asset group. | `CATEGORY` |
| Field | asset location | Where the asset is. | `LOCATION` |
| Field | useful life | Text columns; cast before calculating. | `USEFUL_LIFE`, `REMAINING_LIFE` |

### asset book

One valuation book of one asset, with its status. Use it when disposed, pending or all assets are asked about.

Held in `silver.dim_fixed_asset_books`.
Also called: asset books, valuation book.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| State | capitalized | Current, active assets. | `STATUS = 'Open'` |
| State | not financially activated | Set up but not yet acquired. | `STATUS = 'NoAcquisition'` |
| State | inactive assets | Sold, scrapped or closed. | `STATUS IN ('Sold', 'Scrapped', 'Closed')` |
| Measure | acquisition price in the books | Acquisition cost for any status, after the duplicate check. | `SUM(TRY_CAST(ACQUISITION_PRICE AS DECIMAL(38,2)))` |
| Field | asset status | The status of the asset in the book. | `STATUS` |
| Field | acquisition date | When the asset was acquired. | `ACQUISITION_DATE` |

### asset master record

The descriptive record of one asset (name, type, group, location).

Held in `silver.dim_fixed_assets`.
Also called: asset details, asset name, asset master.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| Field | asset description | Name and type of the asset. | `ASSET_NAME`, `ASSET_TYPE`, `FIXED_ASSET_GROUP_ID` |

### asset transaction

A transaction on an asset (acquisition, depreciation, disposal and others).

Held in `silver.fact_asset_master_transactions`.
Also called: asset transactions, fixed asset transaction, asset movements.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| Measure | asset transaction amount | Amount of the chosen transaction types. Over all types and open assets only it is the book value. | `SUM(TRY_CAST(AMOUNT AS DECIMAL(38,2)))` |
| Field | asset transaction type | 'Net book value' rows record disposals, not current value. | `TRANSACTION_TYPE` |
| Field | asset posting date | The date for period filters. | `POSTING_DATE` |

### asset journal line

A fixed asset journal line with its approval and posting status.

Held in `silver.fact_asset_journal`.
Also called: asset journal, fixed asset journal.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| State | posted journal lines | Posted to the ledger. | `IS_POSTED = 'Yes'` |
| State | unposted journal lines | Not yet posted. | `IS_POSTED = 'No'` |
| Field | approval status | Where the line is in approval. | `WORKFLOW_APPROVAL_STATUS` |

### monthly depreciation

Depreciation per company and month, including draft and unapproved journal lines.

Held in `gold.fa_monthly_depreciation_trend`.
Also called: depreciation trend, depreciation per month.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| Measure | depreciation amount | Depreciation from the journal; say that unposted lines are included. | `SUM(DEPRECIATION)` |
| Field | depreciation month | Month as yyyy-MM text. | `TRANSACTION_YEAR_MONTH` |

### asset disposal

The sale or scrapping of an asset, with its workflow status.

Held in `gold.disposal_workbench`.
Also called: disposals, asset sales, scrapped assets, retirement.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| State | completed disposals | Disposals that are finished. | `STATUS = 'Completed'` |
| Measure | disposed asset count | Distinct assets. | `COUNT(DISTINCT ASSET_ID)` |
| Measure | sale value | Proceeds from disposals. | `SUM(SALE_VALUE)` |
| Field | disposal type | Sale or scrap. | `DISPOSAL_TYPE` |
| Field | disposal date | The date for period filters. | `REQUEST_DATE` |

## gl

```mermaid
flowchart LR
  income_statement["income statement"]
  balance_sheet["balance sheet"]
  actual_cash["actual cash"]
  business_summary["business summary figures"]
  subsidiary_totals["subsidiary ledger totals"]
  journal_entry["general ledger entry"]
  main_account["main account"]
  trial_balance["trial balance"]
  investment_holding["investment holding"]
  journal_entry -->|"is booked to an account"| main_account
```

### income statement

Profit and loss at journal line level. The source for revenue, expenses and net income.

Held in `gold.vw_income_statement`.
Also called: profit and loss, p&l, pnl.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| Measure | revenue | Revenue lines. | `SUM(CASE WHEN IS_SECTION = 'Revenue' THEN PL_AMOUNT ELSE 0 END)` |
| Measure | expenses | Expense lines, stored negative. | `SUM(CASE WHEN IS_SECTION = 'Expenses' THEN PL_AMOUNT ELSE 0 END)` |
| Measure | net income | All lines with their signs. Never use REPORT_AMOUNT, which is always positive. | `SUM(PL_AMOUNT)` |
| Measure | pre tax income | Revenue and expenses, without income taxes. | `SUM(CASE WHEN IS_SECTION IN ('Revenue', 'Expenses') THEN PL_AMOUNT ELSE 0 END)` |
| Field | statement line | Income statement line. | `IS_SECTION`, `IS_LINE` |
| Field | fiscal period | Period columns of the statement. | `FISCAL_YEAR`, `FISCAL_YEAR_QUARTER`, `FISCAL_YEAR_MONTH` |
| Field | statement company | Company code and name. | `LEGAL_ENTITY_CODE`, `LEGAL_ENTITY_NAME` |

### balance sheet

Assets, liabilities and equity by company, account and accounting date.

Held in `gold.vw_balance_sheet`.
Also called: statement of financial position.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| Measure | total assets | Asset side. | `SUM(CASE WHEN BS_LEVEL_1 = 'Asset' AND RE_BUCKET <> 'PY' THEN BS_AMOUNT END)` |
| Measure | total liabilities | Liabilities. | `SUM(CASE WHEN BS_LEVEL_1 = 'Liability' AND RE_BUCKET <> 'PY' THEN BS_AMOUNT END)` |
| Measure | total equity | Equity, counting retained earnings once. | `SUM(CASE WHEN BS_LEVEL_1 = 'Equity' AND RE_BUCKET <> 'PY' THEN BS_AMOUNT END)` |
| Measure | cash and equivalents | The whole Cash Equivalents category, wider than actual cash. Add accounting dates up to the date asked for. | `SUM(CASE WHEN BS_LEVEL_2 = 'Cash Equivalents' AND RE_BUCKET = 'BS' THEN BS_AMOUNT END)` |
| Field | balance sheet level | Statement hierarchy. | `BS_LEVEL_1`, `BS_LEVEL_2`, `BS_LEVEL_3` |
| Field | accounting date | Date of the figures. | `ACCOUNTING_DATE`, `FISCAL_YEAR`, `FISCAL_MONTH` |

### actual cash

Cash in the bank cash accounts of each company. The figures are the entries of each accounting date, so a balance as of a date adds every date on or before it, never that date alone; with no date, add all dates and say the last one. Amounts are in each company's own currency: no total across companies unless they share one. The ready-made cash summary has no date and can differ: use it only when that summary is asked for.

Held in `gold.vw_balance_sheet`.
Also called: bank cash, cash in bank accounts.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| State | bank cash accounts | Accounts that hold actual cash (account numbers starting 109). | `MAIN_ACCOUNT LIKE '109%' AND RE_BUCKET = 'BS'` |
| Measure | actual cash balance | Balance of the bank cash accounts. Keep accounting dates on or before the date asked for, and group by company. | `SUM(CASE WHEN MAIN_ACCOUNT LIKE '109%' AND RE_BUCKET = 'BS' THEN BS_AMOUNT END)` within one company |

### business summary figures

Ready-made summary figures per company and posting schema, one figure per row. Margins are already percentages.

Held in `gold.manage_bus_kpi`.
Also called: dashboard figures, summary figures, ebitda, working capital, gross margin, operating margin.

### subsidiary ledger totals

All-time totals per company. The period name shown does not limit the figures.

Held in `gold.vw_subsidiary_ledgers`.
Also called: subsidiary ledger, subsidiary ledgers.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| Field | subsidiary ledger amounts | Revenue is stored negative, so profit is minus the sum of revenue and expenses. | `TOTAL_ASSET`, `TOTAL_LIABILITIES`, `TOTAL_EQUITY`, `TOTAL_REVENUE`, `TOTAL_EXPENSES` |

### general ledger entry

One accounting line of a general ledger journal.

Held in `gold.vw_fact_kpmg_general_journals_entries`.
Also called: journal entry, journal entries, gl entry, ledger transactions.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| Measure | ledger entry amount | Amount in accounting currency with its sign. | `SUM(TRY_CAST(ACCOUNTING_CURRENCY_AMOUNT AS DECIMAL(38,2)))` |
| Measure | number of ledger entries | Number of lines. | `COUNT(*)` |

### main account

An account of the chart of accounts.

Held in `silver.dim_main_accounts`.
Also called: chart of accounts, gl account.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| Field | account description | Name, type and category of the account. | `MAIN_ACCOUNT_ID`, `NAME`, `MAIN_ACCOUNT_TYPE`, `MAIN_ACCOUNT_CATEGORY` |

### trial balance

Opening balance, movements and closing balance by company and account.

Held in `silver.fact_trail_balance_extractions`.
Also called: trial balances.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| Measure | closing balance | Closing balances; type values are case sensitive. | `SUM(TRY_CAST(CLOSING_BALANCE AS DECIMAL(38,2)))` |
| Field | trial balance account type | Account classification. | `TYPE`, `GL_ACCOUNT`, `COMPANY` |

### investment holding

An investment held by a company.

Held in `gold.mc_investment_portfolio`.
Also called: investment portfolio, investments, holdings.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| Measure | investment value | Value of holdings; check for repeated rows first. | `SUM(VALUE)` |

## recon

```mermaid
flowchart LR
  reconciliation["account reconciliation"]
  reconciling_item["reconciling item"]
  recon_account["reconciliation account"]
  recon_company["reconciliation company"]
  recon_period["reconciliation period"]
  reconciliation -->|"is for an account"| recon_account
  reconciliation -->|"belongs to a period"| recon_period
  reconciliation -->|"belongs to a company"| recon_company
  reconciling_item -->|"explains a reconciliation"| reconciliation
  reconciling_item -->|"is for an account"| recon_account
  reconciling_item -->|"belongs to a period"| recon_period
  reconciling_item -->|"belongs to a company"| recon_company
```

### account reconciliation

The reconciliation of one account for one company and one period.

Held in `silver.adra_account_facts`.
Also called: reconciliation, recon, reconciled account.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| State | finalized | Closed for the period. Independent of the workflow status. | `lower(trim(IS_FINALIZED)) = 'true'` |
| State | pending closure | Open, not yet finalized. | `lower(trim(IS_FINALIZED)) = 'false'` |
| State | outstanding reconciliation | Status other than Approved. Not the same as open; it can include finalized accounts. | `lower(trim(ACCOUNT_STATUS)) <> 'approved'` |
| Measure | number of reconciliations | Rows, one per account per company per period. | `COUNT(*)` |
| Measure | unreconciled difference | Total or largest unexplained amount, as absolute values. | `SUM(TRY_CAST(UNIDENTIFIED_BALANCE_ABS AS DECIMAL(38,2)))` within one period |
| Measure | net unreconciled difference | Unexplained amounts with their signs, so they offset each other. | `SUM(TRY_CAST(UNIDENTIFIED_BALANCE AS DECIMAL(38,2)))` within one period |
| Measure | balance | Account balance in company currency at the period end. | `SUM(TRY_CAST(BALANCE AS DECIMAL(38,2)))` within one period |
| Field | reconciliation status | The workflow step; independent of finalized. | `ACCOUNT_STATUS` |
| Field | who approved | Who approved and when. Not approved while the date is empty. APPROVER_NAME is only the assigned person. | `APPROVED_BY_NAME`, `APPROVED_DATE`, `APPROVER_NAME` |
| Field | who prepared | Who prepared and when. PREPARER_NAME is only the assigned person. | `PREPARED_BY_NAME`, `PREPARED_DATE`, `PREPARER_NAME` |
| Field | who reviewed | Who reviewed and when. REVIEWER_NAME is only the assigned person. | `REVIEWED_BY_NAME`, `REVIEWED_DATE`, `REVIEWER_NAME` |
| Field | supporting documents | Number of documents; empty counts as zero. | `NO_OF_DOCUMENTS` |
| Field | rejections | Times rejected; empty counts as zero. | `NO_OF_REJECTS` |

### reconciling item

A transaction that makes up or explains an account's balance in a reconciliation.

Held in `silver.adra_transaction_facts`.
Also called: reconciling transaction, reconciliation transaction, open item, reconciling items.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| Measure | reconciling item amount | Signed amount of the items. | `SUM(TRY_CAST(AMOUNT AS DECIMAL(38,2)))` within one period |
| Measure | oldest item age | Age in days of the oldest item. | `MAX(TRY_CAST(AGE_DAYS AS INT))` |
| Field | transaction type | Where the item comes from; not its status. | `TRANSACTION_TYPE` |
| Field | transaction status | What still has to happen with the item. | `TRANSACTION_STATUS` |
| Field | age group | Age bucket of the item. | `AGE_GROUP`, `AGE_DAYS` |
| Field | booking date | The column name is spelled with three letters O. | `BOOOKING_DATE` |

### reconciliation account

A balance sheet account that is reconciled. Account numbers repeat across companies and periods.

Held in `silver.adra_account_dimensions`.
Also called: account number, account name, account class, key account.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| Field | account class | Asset, liability or equity. | `ACCOUNT_CLASS` |
| Field | risk rating | Risk level of the account. | `RISK_TYPE` |
| Field | reconciliation type | How the account is reconciled. | `RECONCILIATION_TYPE` |

### reconciliation company

A company (legal entity) that has reconciliations. Its code and name turn a named company into keys.

Held in `silver.adra_legal_entity_dimensions`.
Also called: company, legal entity, entity.

### reconciliation period

An accounting period of a company. The latest period is the one with the greatest end date that has rows.

Held in `silver.adra_period_dimensions`.
Also called: period, accounting period, month end.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| Field | period dates | Cast to timestamp before comparing. | `PERIOD_NAME`, `PERIOD_START`, `PERIOD_END` |

## subledger

```mermaid
flowchart LR
  subledger_journal_line["subledger journal line"]
  subledger_matching["subledger to ledger matching"]
```

### subledger journal line

One line of a Fynapse subledger journal.

Held in `silver.fact_fynapse_slr_journals`.
Also called: fynapse journal, fynapse journals, subledger journal, fynapse.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| Measure | journal lines | Number of lines. | `COUNT(*)` |
| Measure | number of journals | Distinct journals. | `COUNT(DISTINCT JOURNAL_ID)` |
| Measure | net amount | Signed total in reporting currency. A balanced subledger nets to almost zero. | `SUM(REPORTING_AMOUNT)` |
| Measure | gross amount | Total of absolute reporting amounts. | `SUM(ABS(REPORTING_AMOUNT))` |
| Measure | functional amount | Total in functional (local) currency. | `SUM(FUNCTIONAL_AMOUNT)` |
| Field | fynapse entity | The company column. Stored codes can change. | `PARENT_ENTITY` |
| Field | business event | What caused the line. | `BUSINESS_EVENT` |
| Field | source system | The system that sent the line. | `SOURCE_SYSTEM` |
| Field | journal type | Type of journal. | `JOURNAL_TYPE` |
| Field | subledger posting date | The date for period filters. | `CORE_DATE` |
| Field | transaction currency | Transaction amounts add up only within one currency. | `TRANSACTION_CURRENCY`, `TRANSACTION_AMOUNT` |

### subledger to ledger matching

Whether each company, account and date of the subledger matches the general ledger.

Held in `gold.vw_slr_gl_reconciliation`.
Also called: slr gl reconciliation, subledger reconciliation, subledger matching.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| State | accounts missing in the subledger | Ledger entries without a subledger entry. | `matching_status = 'MISSING IN SLR'` |
| State | matched accounts | Subledger and ledger match. | `matching_status = 'MATCH'` |
| Measure | subledger line count compared | Subledger lines in the comparison. | `SUM(slr_line_count)` |
| Measure | ledger line count compared | Ledger lines in the comparison. | `SUM(gl_line_count)` |
