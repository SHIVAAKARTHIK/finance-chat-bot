# Fixed assets

- Current (active) assets = asset book STATUS 'Open'. Include Sold, Scrapped, Closed or NoAcquisition only when the
  question asks about disposed, retired, not yet acquired or all assets.
- Counts, cost, book value and accumulated depreciation by category, company or location: gold.fa_asset_register. It
  holds open assets of a fixed set of companies; if the requested company has no rows, check the silver tables and say so.
  When no company is named, add no company filter, say the figures are open assets only, and name the companies they
  include (read them from the data).
- Book value (net book value, NBV) is not ACQUISITION_PRICE, which is cost. Register: NBV. Silver: sum
  fact_asset_master_transactions.AMOUNT over all transaction types for open assets, joined to the books on company and
  asset number. Never filter TRANSACTION_TYPE = 'Net book value' for current value: those rows record disposals. For
  other transaction questions filter the types you mean.
- CUMULATIVE_DEPRECIATION is stored negative: show it as accumulated depreciation, a positive amount, and say so.
- Cost or invested capital of current assets = register COST; for other statuses use ACQUISITION_PRICE in the books.
- Silver sources have been loaded more than once before: check duplicates at the grain before counting or summing,
  remove them only if found, and say so.
- Depreciation per month: gold.fa_monthly_depreciation_trend; it includes draft and unapproved journal lines, so say so.
  Posted only: silver.fact_asset_journal with IS_POSTED = 'Yes'.
- gold.depreciation_workbench: workflow status and counts (distinct journal and asset). Never total
  MONTHLY_DEPRECIATION.
- gold.capitalization_workbench: assets waiting to be capitalized. AMOUNT repeats on every journal line: count distinct
  assets and take each amount once.
- Disposals: gold.disposal_workbench, counting distinct assets, by month of REQUEST_DATE. BOOK_VALUE and GAIN_LOSS can be
  overstated when an asset has several journal lines: call them indicative.
- gold.fa_capitalized_value_trend covers only assets still open, so earlier months are understated: say so.
- gold.fa_kpi: workflow amounts and counts, where counts are journal lines, not assets. Do not report its "In service"
  amount by company. For disposal stages use the disposal workbench.
- Asset journal to asset: REPLACE(ACCOUNT_DISPLAY_VALUE, '\\', '') = FIXED_ASSET_NUMBER within the same company.
