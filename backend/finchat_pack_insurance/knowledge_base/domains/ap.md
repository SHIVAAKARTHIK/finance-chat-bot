# Accounts payable and procurement

- Open, outstanding or owed supplier invoices and amounts = status 'Ready For Payment' (posted, balance still owed).
  Never use "not Paid": it also picks up invoices that are not posted yet. If the user asks about unpaid or not yet
  approved invoices, show those statuses separately.
- Count invoices as distinct company and invoice, never rows: an invoice can have several rows.
- Without the gold invoice view, the silver open supplier items table holds the same open invoices: every row is an
  unsettled item, amounts are text and negative (flip the sign). Never answer that open invoices cannot be counted.
- The silver invoice header table holds only unposted invoices; its review status is Draft (not submitted), InReview
  (with the approver) or Approved (ready to post). Its approval flag is the same on every row: do not use it.
- Invoice age counts from the invoice date. "Overdue" has no agreed definition: if you use the due date, say so.
- Placeholder invoice dates (very old default dates) distort ageing: check for them, keep them out of the buckets and say
  how many there are.
- Amounts mean different things for header and journal invoices: say so when comparing or averaging across them.
- Matched means the invoice passed matching; Not Matched means it failed and needs review.
- Count purchase orders as distinct company and order number, because an order can have several lines.
- Linking orders to invoices needs the company as well and can multiply amounts: aggregate each side first.
- Say how many invoices or orders a figure is based on.
