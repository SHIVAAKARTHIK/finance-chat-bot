# Reconciliations (ADRA)

- Status and finalized are separate questions: use the concept conditions for open, finalized and outstanding. Say which
  definition you used for "outstanding", because it can include finalized accounts. Compare text with lower(trim()).
- "How many reconciliations" with no condition: give the total and the not-finalized count, and say which is which.
- Company: join adra_legal_entity_dimensions only when the question names or groups by a company. Some account and
  transaction rows have no company record: when grouping, use LEFT JOIN and label them "no company record". When a company or period seems to
  have no data, check for such rows and say they cannot be attributed to a company.
- Period: balances and statuses are per period. "Latest" = the greatest PERIOD_END that has rows for the selection;
  compute it in the query, do not type a period label. If the requested period has no rows, say so and list the periods
  that do.
- Never add balances across periods; for a trend show one value per period.
- Currency: BALANCE, UNIDENTIFIED_BALANCE and the transaction AMOUNT are in each company's own currency. Across
  companies use the *_ENGAGEMENT balance columns, which are in the engagement currency
  (adra_engagement_dimensions.EngagementCurrencyCode names it). Never add AMOUNT across companies: show each company
  separately, grouped by LEGAL_ENTITY_KEY too, so companies without a record are not added together.
  TRANSACTION_AMOUNT is in the item's currency: add it only within one CURRENCY_NAME.
- Unreconciled accounts = UNIDENTIFIED_BALANCE not zero, positive or negative. This differs from not finalized: say
  which you used. Supporting balance = balance less unidentified balance.
- These tables hold no due date for a reconciliation: say so and do not work one out.
- "Total" or "largest" unreconciled difference uses UNIDENTIFIED_BALANCE_ABS; a signed sum is the "net" difference.
- People: PREPARER_NAME, APPROVER_NAME and REVIEWER_NAME are assigned; PREPARED_BY_NAME, APPROVED_BY_NAME and
  REVIEWED_BY_NAME did the work. Approved only when APPROVED_DATE is filled. "Pending with <person>": say which role you
  assumed and offer the others.
- Transactions: TRANSACTION_TYPE (ledger or subledger) is not TRANSACTION_STATUS. "Oldest" = largest AGE_DAYS. The
  booking date column is spelled BOOOKING_DATE.
- Account numbers repeat across companies and periods: show company and period, or ask which one is meant.
- Source of truth: the adra_* tables. The manage_close_* copies are not searchable and queries on them are refused.
- Close tasks are a different thing from reconciliations and are not modelled yet: say so if a question is about tasks.
