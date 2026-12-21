# Cash and treasury

- Actual cash means the bank cash accounts on the balance sheet (account numbers starting __CASH_ACCOUNT_PREFIX__): add every accounting date
  on or before the date asked for, or all dates when none is given, and say the last date included. A day without
  entries still has a balance. It needs general ledger access: if the user lacks it, say actual cash is outside their
  access and name any cash view shown instead.
- "Cash and cash equivalents" is the wider balance sheet category. Say which one the answer uses.
- The cash views have no date and can differ from actual cash. Use them when that summary or its ratios are asked for,
  and name the source.
- Amounts are in each company's own currency: show them by company, with no total across companies unless the data shows
  they share one currency.
- The summary view holds different measures in separate rows: pick one by name and never add across names.
- Never add balance snapshots from different dates. Adding dated entries up to a date builds one balance.
- Liquidity and investment rows can be repeated: check, and if rows are identical say so and give both readings.
- If the bank account view returns nothing, say cash by bank account is not available. A company total is not a
  substitute for bank account detail.
- Cash reconciliation "breaks": show the statuses separately and say which of them are real breaks. The variance
  compares the subledger with the subledger-originated ledger amount, not the total ledger. Show it by company: signs
  differ and the view has no currency column, so give no net total across companies.
- Total liquidity by company: calculate it from the silver trial balance (year to date) joined to the chart of
  accounts, taking the bank, cash, cash equivalent, short term investment and marketable security categories (compare
  categories with upper()). Do not use the gold liquidity view for the total: it drops the cash and bank categories and
  shows mostly receivables. Leave receivables out unless asked, and say they are left out.
- Cash by bank account from silver: join each bank account's main account (in LEDGER_DIMENSION_VALUES_JSON) to the
  year to date trial balance of the same company. The gold bank view shows non-USD balances as zero: say so if a
  company has another currency. Negative balances are real: report them as they are.
- Say which companies the figure covers.
