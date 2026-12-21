# Concept map

Generated from `knowledge_base/concepts/` by `python -m finchat_agents.knowledge.loader --write-index`. Do not edit by hand.

## ap

```mermaid
flowchart LR
  supplier_invoice["supplier invoice"]
  invoice_journal["vendor invoice journal"]
  invoice_journal_line["vendor invoice journal line"]
  open_supplier_item["open supplier item"]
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
| State | outstanding invoices | Open means ready for payment: posted to the supplier ledger with a balance still owed. Approved, pending, awaiting and unmatched invoices are not posted yet, so they are not open invoices. | `STATUS = 'Ready For Payment'` |
| State | paid invoices | Posted and fully settled; nothing is owed. | `STATUS = 'Paid'` |
| State | invoices pending approval | Submitted and waiting for the approver. | `STATUS = 'Pending Approval'` |
| State | approved invoices not yet posted | Approved in the workflow but not posted, so not yet owed in the ledger. | `STATUS = 'Approved'` |
| State | invoices awaiting processing | Captured as a draft or not submitted; nobody has acted on it. | `STATUS = 'Awaiting Processing'` |
| State | unmatched invoices | Failed matching against the order or receipt and needs accounts payable review. | `STATUS = 'Not Matched'` |
| Measure | amount owed to suppliers | Money that is actually owed, which is the invoices ready for payment. Other unpaid statuses are not yet a liability. | `SUM(CASE WHEN STATUS = 'Ready For Payment' THEN TRY_CAST(AMOUNT AS DECIMAL(38,2)) ELSE 0 END)` |
| Measure | payable amount | Invoice amount. It is a net line amount for header invoices and a credit amount for journal invoices. | `SUM(TRY_CAST(AMOUNT AS DECIMAL(38,2)))` |
| Measure | number of supplier invoices | Distinct invoices. The table has one row per invoice source record and status step, so never count rows. | `COUNT(DISTINCT LEGAL_ENTITY, INVOICE)` |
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

### open supplier item

An unsettled supplier item from the payables ledger (silver): each row is an item not yet fully paid, so every invoice in it is still open. The silver source for open supplier invoices and the amount still owed.

Held in `silver.fact_kpmg_vend_payment_bi_vend_trans_open`.
Also called: open supplier items, open vendor items, open vendor transactions, unsettled supplier invoices, amount owed to suppliers.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| Measure | number of open supplier invoices | Distinct invoices per company; one invoice can have several open items. | `COUNT(DISTINCT DATA_AREA_ID, INVOICE)` |
| Measure | amount still owed to suppliers | Amounts are stored as text and as negatives; the sign is flipped to show a positive amount owed. | `-SUM(TRY_CAST(AMOUNT_MST AS DECIMAL(38,2)))` |
| Field | open item due date | Text date: cast it to a date. | `DUE_DATE` |
| Field | open item company | The company (legal entity) code. | `DATA_AREA_ID` |

### purchase order

An order placed with a vendor. Its order status and its approval status are different things.

Held in `silver.fact_purchase_order_headers`.
Also called: purchase orders, procurement order.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| State | open purchase orders | Ordered but not fully received or invoiced. | `PURCHASE_ORDER_STATUS = 'Backorder'` |
| State | invoiced purchase orders | Fully invoiced by the vendor, so closed. | `PURCHASE_ORDER_STATUS = 'Invoiced'` |
| State | cancelled purchase orders | Cancelled; no commitment. | `PURCHASE_ORDER_STATUS = 'Canceled'` |
| State | approved purchase orders | Approved internally but not yet confirmed to the vendor. Confirmed means sent to and binding with the vendor; say which was counted. | `DOCUMENT_APPROVAL_STATUS = 'Approved'` |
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

## audit

```mermaid
flowchart LR
  soc_report["SOC report"]
  soc_link["SOC report link"]
  audit_extract["audit extract"]
```

### SOC report

The register of issued SOC reports: one row per report, with the period it covers, the auditor's opinion, any control exceptions and whether a bridge letter is available. There is no status column; a report with an issue date has been issued.

Held in `gold.vw_audit_soc_report`.
Also called: SOC report, SOC reports, SOC 1 report, auditor opinion, control exceptions, bridge letter.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| Field | SOC report name and issue date | Take the latest issue date for the current report. | `Report`, `Issued` |
| Field | SOC period covered | Stored as text, not dates: show it as written. | `Period_covered` |
| Field | SOC opinion | Unqualified means a clean opinion: the controls were suitably designed and worked. | `Opinion` |
| Field | SOC control exceptions | Free text, not a number: quote it. | `Control_exceptions` |
| Field | SOC bridge letter | A bridge letter covers the time since the SOC period ended. | `Bridge_letter` |

### SOC report link

The links for SOC actions, such as downloading the report or requesting a bridge letter, one row per action.

Held in `gold.vw_audit_soc_report_deepplinks`.
Also called: download SOC report, request bridge letter, SOC report link.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| Field | SOC action link | The action's name and its link: show both. | `Name`, `Link` |

### audit extract

The list of data extracts auditors can pull, with the system each comes from, its format and where to open it. It is a reference list only: it holds no run history, requester, date or status.

Held in `gold.vw_audit_extraction_toolkit`.
Also called: audit extracts, audit data extracts, audit extraction toolkit, extracts auditors can pull, subledger detail extract.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| Field | extract and source system | Name of the extract and where its data comes from. | `Extract`, `Source_system` |
| Field | extract format and link | File format and the link to open it. | `Format`, `Action` |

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
| Measure | cash variance | Subledger amount minus the subledger-originated ledger amount. | `SUM(SLR_VS_GL_VARIANCE)` within one company |
| Measure | subledger cash amount | Cash according to the subledger. | `SUM(SLR_AMOUNT)` within one company |
| Measure | ledger cash amount | Cash according to the ledger, from all journals. | `SUM(GL_TOTAL_AMOUNT)` within one company |

## controls

```mermaid
flowchart LR
  access_review["access review"]
  review_control["review control"]
  area_permission["role permissions by area"]
```

### access review

The monthly access certification: each manager certifies the application access of their direct reports. One row is one manager, reportee, application and access type for the current calendar month. The status is per manager, so all of a manager's rows share it.

Held in `gold.vw_access_review`.
Also called: access reviews, access certification, certification, certify access, user access review, direct reports, reportees, manager review, people reviewed by manager.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| State | pending access reviews | The manager has not certified their team's access this month. | `CERTIFY_ENABLED = true` |
| State | certified access reviews | The manager certified this month. | `CERTIFY_ENABLED = false` |
| Measure | number of access reviews | One review per manager, so count managers, never rows. | `COUNT(DISTINCT MANAGER_EMAIL)` |
| Measure | number of people reviewed | Distinct direct reports under review. | `COUNT(DISTINCT REPORTEE_EMAIL)` |
| Field | access type | The role being reviewed, not a review status. | `ACCESS_TYPE` |
| Field | reviewed application | The application the access is for. | `APPLICATION` |
| Field | reviewed department | Department of the team. | `DEPARTMENT` |
| Field | entities in the access | The companies the access covers, listed in one text; All means every company. | `LEGAL_ENTITY` |
| Field | certification time | Filled once the manager has certified. | `APPROVED_BY`, `APPROVED_TIMESTAMP` |

### review control

The list of review control requirements with their reference and owner. It records no status, result, test date or area, so whether a control passed, failed or is open is not tracked.

Held in `gold.vw_review_controls`.
Also called: review controls, control requirements, control owner, our controls.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| Field | control requirement | Reference and requirement text. | `Ref`, `Requirement` |
| Field | control owner name | Who owns the control. | `Owner` |

### role permissions by area

What each finance role may do in each area of the finance app: one row per area, one column per role. It is a permission matrix, not control results.

Held in `gold.vw_review_controls_access_by_area`.
Also called: permissions by area, which roles can edit, which roles can approve, access by area.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| Field | role permissions | View, Edit, Approve or Export per role; a dash means no access. | `Area`, `CFO`, `Controller`, `AR_Clerk`, `AP_Clerk` |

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
  fixed_asset -->|"is valued by its transactions"| asset_transaction
  asset_book -->|"values an asset"| asset_record
  asset_book -->|"has transactions"| asset_transaction
  asset_transaction -->|"is for an asset"| asset_record
  asset_journal -->|"books against an asset"| asset_record
  disposal -->|"removes an asset"| fixed_asset
  disposal -->|"is for an asset"| asset_record
  disposal -->|"has its gain or loss in"| asset_transaction
```

### fixed asset

A current fixed asset (its asset book is open). The register holds only some companies: use it for one company it holds. For all companies use the asset books with their transactions.

Held in `gold.fa_asset_register`.
Also called: asset, capital asset, asset register, current asset register.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| Measure | asset count | Current assets, one row each. | `COUNT(*)` |
| Measure | invested capital | Acquisition cost of current assets. Cost is not book value. | `SUM(COST)` |
| Measure | NBV | Cost less accumulated depreciation. | `SUM(NBV)` |
| Measure | accumulated depreciation | Depreciation to date, stored negative and shown as a positive amount. | `-SUM(CUMULATIVE_DEPRECIATION)` |
| Measure | share depreciated | The part of cost already depreciated, shown as a percentage. | `(SUM(COST) - SUM(NBV)) / NULLIF(SUM(COST), 0)` |
| Measure | average remaining life | Average remaining life, counted in depreciation periods: convert it to years before judging it. Near-term replacement risk means an asset category averaging under 5 years. | `AVG(TRY_CAST(REMAINING_LIFE AS DOUBLE))` |
| Field | asset category | The fixed asset group. | `CATEGORY` |
| Field | asset location | Where the asset is. | `LOCATION` |
| Field | useful life | Service life of the asset; text, cast before calculating. | `USEFUL_LIFE` |
| Field | remaining life | Depreciation periods still to run; text, and not the same unit as useful life. | `REMAINING_LIFE` |

### asset book

One valuation book of one asset, with its status. Use it when disposed, pending or all assets are asked about.

Held in `silver.dim_fixed_asset_books`.
Also called: asset books, valuation book.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| State | capitalized | Current, active assets. | `STATUS = 'Open'` |
| State | not financially activated | Set up but not yet acquired. | `STATUS = 'NoAcquisition'` |
| State | inactive assets | Sold, scrapped or closed. | `STATUS IN ('Sold', 'Scrapped', 'Closed')` |
| Measure | acquisition price in the books | Acquisition cost for any status. | `SUM(TRY_CAST(ACQUISITION_PRICE AS DECIMAL(38,2)))` |
| Field | asset status | The status of the asset in the book. | `STATUS` |
| Field | acquisition date | When the asset was acquired. | `ACQUISITION_DATE` |
| Field | book service life | Service life in years; text. | `SERVICE_LIFE` |
| Field | book periods remaining | Depreciation periods still to run, and the total periods; text. | `DEPRECIATION_PERIODS_REMAINING`, `DEPRECIATION_PERIODS` |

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
| Measure | gain or loss on disposal | Profit or loss of sold and scrapped assets. | `SUM(CASE WHEN TRANSACTION_TYPE = 'Profit/Loss' AND STATUS IN ('Sold', 'Scrapped') THEN TRY_CAST(AMOUNT AS DECIMAL(38,2)) END)` |
| Field | asset transaction type | 'Net book value' rows record disposals, not current value. | `TRANSACTION_TYPE` |
| Field | asset posting date | The date for period filters. | `POSTING_DATE` |

### asset journal line

A fixed asset journal line with its approval and posting status. The source for depreciation and disposal statuses.

Held in `silver.fact_asset_journal`.
Also called: asset journal, fixed asset journal, depreciation journal, depreciation status, depreciation workflow.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| State | posted journal lines | Posted to the ledger. | `IS_POSTED = 'Yes'` |
| State | unposted journal lines | Not yet posted. | `IS_POSTED = 'No'` |
| State | scheduled asset journal lines | Status Scheduled, not yet submitted for approval. | `IS_POSTED = 'No' AND WORKFLOW_APPROVAL_STATUS = 'NotSubmitted'` |
| State | asset journal lines pending approval | Status Pending Approval. | `IS_POSTED = 'No' AND WORKFLOW_APPROVAL_STATUS = 'PendingApproval'` |
| State | approved asset journal lines not posted | Status Not Posted, approved but not yet in the ledger. | `IS_POSTED = 'No' AND WORKFLOW_APPROVAL_STATUS = 'Approved'` |
| State | approved and posted asset journal lines | Status Posted. | `IS_POSTED = 'Yes' AND WORKFLOW_APPROVAL_STATUS = 'Approved'` |
| Measure | asset journal line count | Journal lines, not assets; filter the transaction type. | `COUNT(*)` |
| Field | approval status | Where the line is in approval. | `WORKFLOW_APPROVAL_STATUS` |
| Field | asset journal transaction type | Acquisition, depreciation, sale or scrap. | `TRANSACTION_TYPE` |

### monthly depreciation

Depreciation per company and month, including draft and unapproved journal lines.

Held in `gold.fa_monthly_depreciation_trend`.
Also called: depreciation trend, depreciation per month.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| Measure | depreciation amount | Depreciation from the journal; say that unposted lines are included. | `SUM(DEPRECIATION)` |
| Field | depreciation month | Month as yyyy-MM text. | `TRANSACTION_YEAR_MONTH` |

### asset disposal

The sale or scrapping of an asset, taken from the asset journal with its approval and posting status.

Held in `silver.fact_asset_journal`.
Also called: disposals, asset sales, scrapped assets, retirement.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| State | disposal journal lines | Sales and scraps at any status. | `TRANSACTION_TYPE IN ('DisposalSale', 'DisposalScrap')` |
| State | completed disposals | Disposals that are approved and posted. | `TRANSACTION_TYPE IN ('DisposalSale', 'DisposalScrap') AND IS_POSTED = 'Yes' AND WORKFLOW_APPROVAL_STATUS = 'Approved'` |
| Measure | disposed asset count | Distinct assets, counted with their company. | `COUNT(DISTINCT CASE WHEN TRANSACTION_TYPE IN ('DisposalSale', 'DisposalScrap') THEN struct(DATA_AREA_ID, ACCOUNT_DISPLAY_VALUE) END)` |
| Measure | sale value | Proceeds from sales, debit plus credit of the sale lines. | `SUM(CASE WHEN TRANSACTION_TYPE = 'DisposalSale' THEN TRY_CAST(DEBIT_AMOUNT AS DECIMAL(38,2)) + TRY_CAST(CREDIT_AMOUNT AS DECIMAL(38,2)) END)` |
| Field | disposal type | Sale or scrap. | `TRANSACTION_TYPE` |
| Field | disposal date | Journal date as text, used for period filters. | `TRANS_DATE` |

## gl

```mermaid
flowchart LR
  income_statement["income statement"]
  balance_sheet["balance sheet"]
  actual_cash["actual cash"]
  business_summary["business summary figures"]
  subsidiary_totals["subsidiary ledger totals"]
  journal_entry["general ledger entry"]
  close_journal_entry["close journal entry"]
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
| Measure | revenue | Revenue lines, for a named period or a breakdown. | `SUM(CASE WHEN IS_SECTION = 'Revenue' THEN PL_AMOUNT ELSE 0 END)` |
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
| State | bank cash accounts | Accounts that hold actual cash (account numbers starting __CASH_ACCOUNT_PREFIX__). | `MAIN_ACCOUNT LIKE '__CASH_ACCOUNT_PREFIX__%' AND RE_BUCKET = 'BS'` |
| Measure | actual cash balance | Balance of the bank cash accounts. Keep accounting dates on or before the date asked for, and group by company. | `SUM(CASE WHEN MAIN_ACCOUNT LIKE '__CASH_ACCOUNT_PREFIX__%' AND RE_BUCKET = 'BS' THEN BS_AMOUNT END)` within one company |

### business summary figures

Ready-made summary figures per company and posting schema, one figure per row. Margins are already percentages. The source for total revenue when no period or breakdown is named. Take the year to date amount of the revenue row, under the __DEFAULT_POSTING_SCHEMA__ posting schema unless another is named.

Held in `gold.manage_bus_kpi`.
Also called: total revenue, headline revenue, year to date revenue, dashboard figures, summary figures, ebitda, working capital, gross margin, operating margin.

### subsidiary ledger totals

One row per company whose previous period is still open, with trial balance closing balances added up by account type. The trial balance has no period, so the figures are not limited to the period shown. Use only when the user names the subsidiary ledgers.

Held in `gold.vw_subsidiary_ledgers`.
Also called: subsidiary ledger, subsidiary ledgers.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| Field | subsidiary ledger amounts | Trial balance closing balances by account type. The signs of revenue and expenses are not confirmed: show them as stored and say so; do not derive a profit from them. | `TOTAL_ASSET`, `TOTAL_LIABILITIES`, `TOTAL_EQUITY`, `TOTAL_REVENUE`, `TOTAL_EXPENSES` |

### general ledger entry

One accounting line of a general ledger journal.

Held in `gold.vw_fact_kpmg_general_journals_entries`.
Also called: journal entry, journal entries, gl entry, ledger transactions.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| Measure | ledger entry amount | Amount in accounting currency with its sign. | `SUM(TRY_CAST(ACCOUNTING_CURRENCY_AMOUNT AS DECIMAL(38,2)))` |
| Measure | number of ledger entries | Number of lines. | `COUNT(*)` |

### close journal entry

A journal entry in close management, automated (from Fynapse) or manual.

Held in `gold.manage_close_journal_entries`.
Also called: automated journal entries, manual journal entries, automated journals, manual journals, manual versus automated.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| State | automated entries | Entries from the Fynapse ledger journal. | `lower(trim(TYPE)) = 'automated'` |
| State | manual entries | Every other entry. | `lower(trim(TYPE)) = 'manual'` |
| Measure | close journal entry count | Entries, one row each. | `COUNT(*)` |

### main account

An account of the chart of accounts.

Held in `silver.dim_main_accounts`.
Also called: chart of accounts, gl account.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| Field | account description | Name, type and category of the account. | `MAIN_ACCOUNT_ID`, `NAME`, `MAIN_ACCOUNT_TYPE`, `MAIN_ACCOUNT_CATEGORY` |

### trial balance

Opening balance, movements and closing balance by company and account. Every account is stored three times (month, quarter and year to date, with the same balances), so always filter TB_DATES_ENUM = 'YTD'. Revenue is stored as a negative (credit) amount: show it as positive.

Held in `silver.fact_trail_balance_extractions`.
Also called: trial balances.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| Measure | closing balance | Closing balances with TB_DATES_ENUM = 'YTD' only; type values are case sensitive. | `SUM(TRY_CAST(CLOSING_BALANCE AS DECIMAL(38,2)))` |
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
  close_task["close task"]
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

### close task

A task in the period-end close checklist. Its work status, approval status and finalized flag are separate.

Held in `silver.adra_tasks_task_facts`.
Also called: close tasks, period end tasks, close checklist, month end tasks.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| State | close tasks not started | No work has begun. | `TASK_STATUS = 'Not Started'` |
| State | finalized close tasks | Complete and locked. | `lower(TASK_IS_FINALIZED) = 'true'` |
| State | open close tasks | Not yet finalized. | `lower(TASK_IS_FINALIZED) <> 'true'` |
| Measure | number of close tasks | One row per task. | `COUNT(DISTINCT TASK_KEY)` |
| Field | close task status | Not Started, In Progress, Prepared or Closed. | `TASK_STATUS` |
| Field | close task approval | Whether the approver has signed the task off. | `TASK_APPROVAL_STATUS` |
| Field | close task due date | When the task is due; overdue is past this and not finalized. | `TASK_DUE_DATE_TIME` |

### account reconciliation

The reconciliation of one account for one company and one period.

Held in `silver.adra_account_facts`.
Also called: reconciliation, recon, reconciled account, account period reconciliation.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| State | finalized | Closed for the period. Independent of the workflow status. | `lower(trim(IS_FINALIZED)) = 'true'` |
| State | pending closure | Open, not yet finalized. | `lower(trim(IS_FINALIZED)) = 'false'` |
| State | outstanding reconciliation | Status other than Approved. Not the same as open; it can include finalized accounts. | `lower(trim(ACCOUNT_STATUS)) <> 'approved'` |
| State | approved status | Workflow status Approved. | `lower(trim(ACCOUNT_STATUS)) = 'approved'` |
| State | prepared status | Workflow status Prepared, awaiting approval. | `lower(trim(ACCOUNT_STATUS)) = 'prepared'` |
| State | not prepared status | Workflow status Not prepared. | `lower(trim(ACCOUNT_STATUS)) = 'not prepared'` |
| State | reviewed ok status | Workflow status Reviewed - OK, a status of its own and not Approved. | `lower(trim(ACCOUNT_STATUS)) = 'reviewed - ok'` |
| State | reconciliation with a difference | An unidentified balance that is not zero, positive or negative. Not the same as not finalized. | `COALESCE(TRY_CAST(UNIDENTIFIED_BALANCE AS DECIMAL(38,2)), 0) <> 0` |
| Measure | number of reconciliations | Rows, one per account per company per period. | `COUNT(*)` |
| Measure | unreconciled difference | Total or largest unexplained amount of one company, as absolute values, in the company's currency. | `SUM(TRY_CAST(UNIDENTIFIED_BALANCE_ABS AS DECIMAL(38,2)))` within one period and one company |
| Measure | net unreconciled difference | Unexplained amounts of one company with their signs, so they offset each other. | `SUM(TRY_CAST(UNIDENTIFIED_BALANCE AS DECIMAL(38,2)))` within one period and one company |
| Measure | unreconciled difference across companies | Total absolute unexplained amount of several companies, in the engagement currency. | `SUM(TRY_CAST(UNIDENTIFIED_BALANCE_ENGAGEMENT_ABS AS DECIMAL(38,2)))` within one period |
| Measure | balance | Account balance of one company, in the company's currency, at the period end. | `SUM(TRY_CAST(BALANCE AS DECIMAL(38,2)))` within one period and one company |
| Measure | balance across companies | Account balances of several companies, in the engagement currency. | `SUM(TRY_CAST(BALANCE_ENGAGEMENT AS DECIMAL(38,2)))` within one period |
| Measure | supporting balance | The part of the balance that the reconciling items support, balance less unidentified balance. | `SUM(TRY_CAST(BALANCE AS DECIMAL(38,2)) - TRY_CAST(UNIDENTIFIED_BALANCE AS DECIMAL(38,2)))` within one period and one company |
| Field | reconciliation status | The workflow step; independent of finalized. | `ACCOUNT_STATUS` |
| Field | who approved | Who approved and when. Not approved while the date is empty. APPROVER_NAME is only the assigned person. | `APPROVED_BY_NAME`, `APPROVED_DATE`, `APPROVER_NAME` |
| Field | who prepared | Who prepared and when. PREPARER_NAME is only the assigned person. | `PREPARED_BY_NAME`, `PREPARED_DATE`, `PREPARER_NAME` |
| Field | who reviewed | Who reviewed and when. REVIEWER_NAME is only the assigned person. | `REVIEWED_BY_NAME`, `REVIEWED_DATE`, `REVIEWER_NAME` |
| Field | supporting documents | Number of documents; empty counts as zero. | `NO_OF_DOCUMENTS` |
| Field | rejections | Times rejected; empty counts as zero. | `NO_OF_REJECTS` |
| Field | ADRA link | Link that opens the account in ADRA. | `BALANCER_ACCOUNT_URL` |

### reconciling item

A transaction that makes up or explains an account's balance in a reconciliation.

Held in `silver.adra_transaction_facts`.
Also called: reconciling transaction, reconciliation transaction, reconciliation detail, open item, reconciling items.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| Measure | reconciling item amount | Signed amount of one company's items, converted into that company's currency. | `SUM(TRY_CAST(AMOUNT AS DECIMAL(38,2)))` within one period and one company |
| Measure | original currency amount | Signed amount in the currency of the item itself. | `SUM(TRY_CAST(TRANSACTION_AMOUNT AS DECIMAL(38,2)))` within one period and one currency |
| Measure | oldest item age | Age in days of the oldest item. | `MAX(TRY_CAST(AGE_DAYS AS INT))` |
| Field | transaction type | Where the item comes from; not its status. | `TRANSACTION_TYPE` |
| Field | transaction status | What still has to happen with the item. | `TRANSACTION_STATUS` |
| Field | age group | Age bucket of the item. | `AGE_GROUP`, `AGE_DAYS` |
| Field | item currency | The item's currency and its rate into the company's currency. | `CURRENCY_NAME`, `CURRENCY_RATE` |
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
| Field | key account flag | Whether the account is marked as a key account; compare with lower(trim()) = 'true'. | `IS_KEY_ACCOUNT` |

### reconciliation company

A company (legal entity) that has reconciliations. Its code and name turn a named company into keys.

Held in `silver.adra_legal_entity_dimensions`.
Also called: company, legal entity, entity.

### reconciliation period

An accounting period of a company. The latest period is the one with the greatest end date that has rows.

Held in `silver.adra_period_dimensions`.
Also called: period, accounting period, month end, close period.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| Field | period dates | Cast to timestamp before comparing. | `PERIOD_NAME`, `PERIOD_START`, `PERIOD_END` |

## subledger

```mermaid
flowchart LR
  subledger_journal_line["subledger journal line"]
  subledger_matching["subledger to ledger matching"]
  subledger_balance["subledger summary balance"]
  loss_ultimates["ultimates analysis"]
```

### subledger journal line

One line of a Fynapse subledger journal.

Held in `silver.fact_fynapse_slr_journals`.
Also called: fynapse journal, fynapse journals, subledger journal, fynapse, slr line.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| State | subledger debit lines | Lines with a positive amount. | `TRANSACTION_AMOUNT > 0` |
| State | subledger credit lines | Lines with a negative amount. | `TRANSACTION_AMOUNT < 0` |
| Measure | journal lines | Number of lines. | `COUNT(*)` |
| Measure | number of journals | Distinct journals. | `COUNT(DISTINCT JOURNAL_ID)` |
| Measure | net amount | Signed total in reporting currency. Debits and credits cancel, so a balanced subledger nets to almost zero. | `SUM(REPORTING_AMOUNT)` within one reporting currency |
| Measure | gross amount | Total of absolute reporting amounts. | `SUM(ABS(REPORTING_AMOUNT))` within one reporting currency |
| Measure | functional amount | Total in functional (local) currency. | `SUM(FUNCTIONAL_AMOUNT)` within one functional currency |
| Measure | subledger transaction amount | Total in the currency of the transaction. | `SUM(TRANSACTION_AMOUNT)` within one transaction currency |
| Field | fynapse entity | The company column. Stored codes can change. | `PARENT_ENTITY` |
| Field | business event | What caused the line. | `BUSINESS_EVENT` |
| Field | line of business | Line of business and actuarial line of business. | `LOB`, `ASLOB` |
| Field | business segment | A segment within the company, not the company. | `CHILD_ENTITY` |
| Field | source transaction | The business transaction behind the lines. | `SOURCE_TRANSACTION_ID` |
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
| Measure | subledger to ledger difference | Size of the differences of one company, as absolute values, because signed amounts cancel. | `SUM(ABS(slr_gl_difference))` within one company |
| Measure | ledger amount compared | Absolute ledger amounts of one company in the comparison. | `SUM(ABS(d365_amount))` within one company |
| Measure | subledger amount compared | Absolute subledger amounts of one company in the comparison. | `SUM(ABS(mdp_slr_amount))` within one company |

### subledger summary balance

Monthly movements and running balances of the subledger by account and business dimensions.

Held in `gold.fact_journal_entry_subledger_summary_balance`.
Also called: subledger summary, subledger balances, summary balance.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| Measure | month to date movement | Movement of a posting month; months can be added. | `SUM(MTD_AMOUNT)` within one company and one currency |
| Measure | quarter to date balance | Running total within the quarter. | `SUM(QTD_AMOUNT)` within one posting month, company and currency |
| Measure | year to date balance | Running total within the year. | `SUM(YTD_AMOUNT)` within one posting month, company and currency |
| Measure | life to date balance | Running total of all months. | `SUM(LTD_AMOUNT)` within one posting month, company and currency |
| Field | summary posting month | Taken from the journal core date. | `JL_POSTING_YEAR`, `JL_POSTING_MONTH`, `JL_POSTING_QUARTER` |

### ultimates analysis

Insurance losses and reserves as life to date balances by posting month.

Held in `gold.vw_ultimates_analysis`.
Also called: ultimates, ultimate loss, ultimate losses, loss reserves.

| Kind | Term | Meaning | In the data |
|---|---|---|---|
| Measure | total ultimates | Incurred loss and expense plus their reserves for losses not yet reported. | `SUM(Ultimates)` within one posting month |
| Measure | incurred loss | Losses incurred. | `SUM(Incurred_Loss)` within one posting month |
| Measure | incurred loss adjustment expense | Loss adjustment expense incurred. | `SUM(Incurred_LAE)` within one posting month |
| Measure | IBNR loss | Reserve for losses incurred but not reported. | `SUM(IBNR_Loss)` within one posting month |
| Measure | IBNR loss adjustment expense | Reserve for expense on losses not yet reported. | `SUM(IBNR_LAE)` within one posting month |
| Field | accident year | Year in which the loss happened. | `Accident_Year` |
