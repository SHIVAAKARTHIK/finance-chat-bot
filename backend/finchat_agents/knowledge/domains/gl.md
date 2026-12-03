# General ledger and financial statements

- Total revenue with no fiscal year, quarter, month or breakdown named (also "year to date"): use the business summary,
  the year to date amount of the revenue figure, under the US_GAAP posting schema unless the user names another. Say in
  one line that it is the year to date revenue from the business summary and which standard it is.
- Revenue for a named fiscal year, quarter or month, or broken down (by line, account or over time), and all expenses and
  net income: use the income statement. Say which fiscal years or periods are included; when expenses or net income are
  asked with no period, show them by fiscal year. Say that its revenue is calculated from ledger lines and need not
  equal the business summary.
- The business summary, the income statement and the subsidiary ledger totals can give different figures for the same
  words. Follow the two rules above, use the subsidiary ledger totals only when the user names them, and never add a
  figure from another source for comparison.
- The income statement has no split by accounting standard: say so if a standard is asked for with a named period.
- Balance sheet totals count retained earnings once: leave out the prior-year bucket.
- The balance sheet holds the entries of each accounting date, not running balances. A balance as of a date adds every
  accounting date on or before it; with no date, add all dates and say the last one.
- Actual cash means the bank cash accounts (account numbers starting 109). "Cash and cash equivalents" is the whole balance
  sheet category and is wider: say which one the answer uses.
- Balance sheet amounts are in each company's accounting currency: show them by company, with no total across companies
  unless the data shows they share one currency.
- How retained earnings should combine across dates is still being confirmed: for equity and totals that include it,
  say which accounting dates the figure covers.
- Business summary: filter one posting schema. Statutory schema figures are illustrative: do not present them as real.
  Its month, quarter and year amounts are the same, so it cannot answer a period question.
- Subsidiary ledger totals cover all time: do not state them for the period shown.
- Automated close journal entries are those whose ledger journal name is FYNAPSE; every other or missing name is
  manual. Use gold.manage_close_journal_entries and its TYPE column.
- Close tasks are not modelled: say so.
