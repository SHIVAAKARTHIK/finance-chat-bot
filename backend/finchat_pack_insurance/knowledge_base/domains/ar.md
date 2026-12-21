# Accounts receivable

- "Total receivables" means all open items; "overdue" means past the due date. Say which one the figure is.
- Overdue and due soon are worked out from today's date, so results change daily: say the date.
- The summary view holds different measures in separate rows: pick one by name and never add across names. It has no
  transaction detail.
- Say how many items and customers a figure is based on, so a small result is not read as complete coverage.
- If a list view returns nothing, say there are no such items today. Do not substitute another figure.
- Ageing is days past the due date, worked out from today; there are no stored ageing buckets. The overdue list's
  suggested reminder step is the same for every item and is not a real collection status: do not report it.
- When the receivables tables hold no rows, say there is no receivables data, not that the amount is zero.
- Early payment discounts still available (silver open customer items): discount date today or later and a possible
  discount that is not zero. Due in the next 7 days includes items due today.
- Open amount by company: the summary view's total receivables row, or the silver open customer items (sum of
  AMOUNT_CUR by DATA_AREA_ID). Never add up amounts from the list views.
- Known problems in the gold collection views, under review: the summary view's early payment discount value actually
  counts long overdue items, so do not report it; its current receivables row is in company currency, unlike the
  others; the overdue list can repeat rows and shifts the invoice date back a month; the due-soon and discount lists
  leave out items with no customer record, so they undercount. Say the relevant problem in one line.
