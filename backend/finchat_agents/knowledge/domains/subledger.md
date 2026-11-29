# Subledger (Fynapse)

- Company = PARENT_ENTITY in the journals and slr_entity in the matching view, whose codes can differ in case: compare
  with upper(trim()). Stored codes can change, so check the current values.
- Period: use CORE_DATE. FISCAL_YEAR and PERIOD may be empty; check before filtering on them.
- If every amount in a result is zero or empty, say the amounts are not populated and report counts instead.
- The gold journal view is the same data as the silver table.
- Revenue, profit and loss and trial balance questions are not answerable from the subledger journals.
