# Glossary

Business terms users type, and what they mean in the data. One `##` entry per term; `Aliases:` lists other words
for the same thing. `Status: draft` entries are working definitions not yet confirmed by Finance: use them, and say
in the answer which definition was used.

Terms of an area that has an ontology (`ontology/<area>.yaml`) are defined there, not here.

## pending with a person
Aliases: pending with, assigned to, waiting on
Status: draft
Ambiguous: preparer, approver or assignee? Answer with the most likely reading (assigned preparer for not-prepared
items, assigned approver for prepared items), say which, and offer the other. Person filters need PII permission.

## latest period
Aliases: latest, current period, most recent period
The period with the greatest end date that has data for the entity (ADRA: PERIOD_END in adra_period_dimensions;
Fynapse: max CORE_DATE). Say which period was used.

## reversal
Aliases: reversals, reversed lines
Status: draft
Tables: silver.fact_fynapse_slr_journals
Working definition: a line whose REVERSES column is populated. Not confirmed by Finance; say so.

## line of business
Aliases: lob
Tables: silver.fact_fynapse_slr_journals
Column LOB. It is currently empty on all lines: say it is not populated instead of inventing categories.

## in service
Status: draft
Tables: silver.fact_asset_master_transactions
Fixed asset transactions with status Open that count as actively in service (column to be confirmed).

## WIP
Aliases: work in progress
Abbreviation: work in progress.

## performance
Ambiguous. Ask, or answer the most likely reading and offer the others: revenue, profit margin, or depreciation?
