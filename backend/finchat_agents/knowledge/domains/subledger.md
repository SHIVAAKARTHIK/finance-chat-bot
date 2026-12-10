# Subledger (Fynapse)

- Company = PARENT_ENTITY in the journals and slr_entity in the matching view, whose codes can differ in case: compare
  with upper(trim()). Stored codes can change, so check the current values. CHILD_ENTITY is a business segment.
- Period: use CORE_DATE. FISCAL_YEAR and PERIOD may be empty; check before filtering on them.
- Debit = positive amount, credit = negative. A journal balances when its lines add to zero: check journal by journal.
- Signed totals cancel. A total of zero does not show that amounts are missing: use absolute values or count the
  non-zero rows before saying so.
- Currency: add TRANSACTION_AMOUNT within one TRANSACTION_CURRENCY and FUNCTIONAL_AMOUNT within one
  FUNCTIONAL_CURRENCY; use REPORTING_AMOUNT across companies.
- The subledger journals have no posted status: say so when asked what is posted or unposted.
- Matching view: one row per company, account and date. Show differences per company, as absolute values.
  'MISSING IN SLR' means the ledger has entries the subledger lacks.
- Summary balance view: MTD can be added across months; QTD, YTD and LTD are running totals, so take one posting month.
  It adds transaction amounts and has no currency column: if the journals hold more than one transaction currency, use
  the journals. 'NVS' in a dimension means no value.
- Ultimates view: life to date balances, so take one posting month.
- Journal lines, volumes and totals: use the silver journal table, even though gold comes first elsewhere. It is the
  complete source and the gold copy of it may not exist. The other gold views built on it are reports that keep only
  some accounts, so their totals never match the journals.
- By company: group by PARENT_ENTITY. Never group by COMPANY, which is not a company code, and do not rely on
  CHILD_ENTITY, which can be empty.
- Contra lines (CONTRA_FLAG = 'Contra') are automatic mirror lines: leave them out of business totals and counts, and
  keep them only to check that a journal balances.
- Subledger against general ledger: accounts that are in both agree; differences come from entries posted only in the
  general ledger (asset cost, clearing, payables, depreciation) and are expected. Compare the accounts the subledger
  feeds, and say this when showing a gap.
- The gold summary balance is already netted by account, so its debit and credit totals are smaller than the journal
  lines: for debits, credits or journal counts use the silver journals.
- Revenue, profit and loss and trial balance questions are not answerable from the subledger journals.
