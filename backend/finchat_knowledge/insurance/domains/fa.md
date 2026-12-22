# Fixed assets

- Current (active) assets = asset book STATUS 'Open'. Include Sold, Scrapped, Closed or NoAcquisition only when the
  question asks about disposed, retired, not yet acquired or all assets.
- gold.fa_asset_register holds open assets of only some companies, because the view keeps a fixed company list. Never
  present it as all companies. It shows open books only: sold and closed ones are left out.
- Counts, cost, book value and accumulated depreciation:
  - No company named, or more than one: use silver. Take silver.dim_fixed_asset_books with STATUS 'Open'; cost =
    ACQUISITION_PRICE. Join fact_asset_master_transactions on company and asset number and total per company and asset
    first, taking cost once, so cost is not repeated. Book value = AMOUNT of all transaction types; accumulated
    depreciation = types 'Depreciation' and 'Depreciation adjustment', stored negative: show it as a positive amount.
  - One named company: the register when it has rows for that company, otherwise the silver way.
  - When no company is named, add no company filter, say the figures are open assets only, and name the companies they
    include (read them from the data).
- Book value (net book value, NBV) is not ACQUISITION_PRICE, which is cost. Never filter TRANSACTION_TYPE =
  'Net book value' for current value: those rows record disposals. For other transaction questions filter the types you
  mean.
- USEFUL_LIFE (books: SERVICE_LIFE) is years. REMAINING_LIFE (books: DEPRECIATION_PERIODS_REMAINING) is periods, not
  years. Books: years = remaining / DEPRECIATION_PERIODS x SERVICE_LIFE. Register: divide by 365 only after checking it
  counts days (about 365 per year of useful life). All companies: use the open books.
- Near-term replacement risk: categories whose average remaining life is under 5 years; give their book value and share
  of the total, and state this definition.
- Asset books and transactions have no currency column; fact_asset_journal.CURRENCY_CODE shows each company's currency.
  Never add up companies whose currencies differ.
- Join asset tables on company and asset number: companies reuse asset numbers.
- Depreciation per month: gold.fa_monthly_depreciation_trend; it includes draft and unapproved journal lines, so say so.
  Posted only: silver.fact_asset_journal with IS_POSTED = 'Yes'.
- Depreciation and disposal statuses, counts and lists: silver.fact_asset_journal (types 'Depreciation', 'DisposalSale',
  'DisposalScrap'). Not posted and 'NotSubmitted' = Scheduled; not posted and 'PendingApproval' = Pending Approval; not
  posted and 'Approved' = Not Posted; posted and 'Approved' = Posted (a disposal in this state is Completed).
- Disposed assets: count distinct company and asset, by month = substr(TRANS_DATE, 1, 7). Sale value = debit plus credit
  of DisposalSale lines. Gain or loss: master transactions of type 'Profit/Loss' with STATUS Sold or Scrapped.
- Asset journal to asset: REPLACE(ACCOUNT_DISPLAY_VALUE, '\\', '') = FIXED_ASSET_NUMBER within the same company.
- gold.depreciation_workbench and gold.disposal_workbench are not used: take disposals from silver.fact_asset_journal.
  One asset can have two disposal requests, so count book value once per company and asset. A disposal can be completed
  while the asset book is still open, and gain or loss exists only once the asset is marked Sold or Scrapped: say so
  when it matters.
- Assets waiting to be capitalized: asset books with STATUS 'NoAcquisition', counted by company and asset. In
  gold.capitalization_workbench AMOUNT repeats on every journal line.
- gold.fa_capitalized_value_trend covers only assets still open, so earlier months are understated: say so.
- gold.fa_kpi: workflow amounts and counts, where counts are journal lines, not assets. Its "In service" amount is the
  all-company total repeated on each company: never report it for a company.
