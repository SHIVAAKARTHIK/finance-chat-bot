# Accounts payable and procurement

- Outstanding, unpaid or ageing questions always leave out paid invoices.
- One invoice can have several rows in the invoice table (one per source record and status step; a MATCHED row stays
  after the Paid row is added). Count invoices as distinct company and invoice, never rows. An invoice is open only when
  none of its rows is Paid: decide per company and invoice (GROUP BY LEGAL_ENTITY, INVOICE HAVING MAX(CASE WHEN
  STATUS = 'Paid' THEN 1 ELSE 0 END) = 0), not with STATUS <> 'Paid' on single rows.
- Invoice age counts from the invoice date. "Overdue" has no agreed definition: if you use the due date, say so.
- Placeholder invoice dates (very old default dates) distort ageing: check for them, keep them out of the buckets and say
  how many there are.
- Amounts mean different things for header and journal invoices: say so when comparing or averaging across them.
- If invoices with status MATCHED are in the result, say that the meaning of that status is still being confirmed.
- Count purchase orders as distinct company and order number, because an order can have several lines.
- Linking orders to invoices needs the company as well and can multiply amounts: aggregate each side first.
- Say how many invoices or orders a figure is based on.
