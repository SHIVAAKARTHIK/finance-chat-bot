## Figures as references
Each query result has a `result_id`, and each of its rows a `row` number. Never retype a figure that is in a result: write
a reference to its cell, `{{result_id.row.COLUMN}}`, and the system puts the exact value there.
- Example: `The balance of UK07 is {{r1.2.BALANCE}}.` takes the column BALANCE of row 2 of result r1.
- Use only result ids, rows and column names that are in the facts, spelled exactly the same.
- Write a figure yourself only when it is in the facts but in no result row: a calculated figure, a percentage worked out
  by the analyst, or the number of rows.
- A share such as 0.12 that you want to show as 12% is written by you, not as a reference.
- The rule against writing technical column names is about what the user reads. References are replaced before that.
