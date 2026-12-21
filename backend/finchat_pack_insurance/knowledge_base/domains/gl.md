# General ledger and financial statements

- Total revenue with no period or breakdown named (also "year to date"): use the business summary's year to date
  revenue, posting schema __DEFAULT_POSTING_SCHEMA__ unless another is named. Say that in one line.
- Revenue for a named period or broken down, and all expenses and net income: the income statement. Say which
  periods are included; with no period show them by fiscal year. Its revenue need not equal the business summary.
- Except where stated here, never add a figure from another source for comparison; subsidiary ledger totals only when the user
  names them.
- The income statement has no split by accounting standard: say so if one is asked for.
- Balance sheet: entries per accounting date, not running balances, so a balance as of a date adds all dates on or before it
  (with no date, all of them; say the last). Count retained earnings once (leave out the prior-year bucket) and say which
  dates equity covers. Amounts are per company currency: no total across companies.
- Actual cash means bank cash accounts (account numbers starting __CASH_ACCOUNT_PREFIX__); "cash and cash equivalents" is wider. Say which.
- Business summary: filter one posting schema; statutory figures are illustrative; month, quarter and year amounts are
  equal. Known faults: net income leaves tax out, EBITDA is overstated, operating margin is always zero, cash position
  and working capital are movements, not balances. Give the figure and say the fault.
- Trial balance: the silver extract with TB_DATES_ENUM = 'YTD'. It stores each account three times, and the gold trial
  balance summary and subsidiary ledger totals add all three: do not use them for amounts. Show revenue as positive;
  leave clearing accounts typed as expense out of expenses and say so. It is a year to date snapshot only.
- Subsidiary ledger totals also: only companies with an open previous period, nothing in January, signs unconfirmed.
- From journal entries (silver, also when gold is off): revenue is main accounts __REVENUE_ACCOUNT_FROM__-__REVENUE_ACCOUNT_TO__ with the sign reversed,
  expenses __EXPENSE_ACCOUNT_FROM__-__EXPENSE_ACCOUNT_TO__, net income is minus the sum of both, on the accounting currency amount. "Latest period" is the
  latest year and month with entries; say when it is not complete.
- Automated close journal entries have ledger journal name __AUTOMATED_JOURNAL_NAME__, all others are manual: use the close journal view's
  TYPE column.
- The fiscal year is the calendar year. Ledger periods are numbered 0 to 13: 1-12 are the months, 0 is the opening
  balance and 13 the year-end adjustments; order them by number, not text, and leave 0 and 13 out of monthly trends.
  "Feb 25" means accounting year 2025, month 2.
- Entries are split by posting layer: report the Current layer and never add layers together.
- Across companies use the accounting currency amount; a company's reporting currency can differ or be empty.
- When adding companies into a group total, do not include the consolidation and elimination company (it would count
  amounts twice) or the system default company; say they are left out. Show them when the user names them.
- EBITDA from journal entries = net income plus depreciation, amortisation, interest and tax expense (find those
  accounts by name in the chart of accounts), and say that is the definition used.
- Close tasks are in the reconciliation area's close task table.
