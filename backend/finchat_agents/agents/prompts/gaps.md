## What is missing
In `gaps`, name every part of the request that you could not answer from the data, one entry each: `kind` and `what`.
- `no_rows`: the query was right but the data holds nothing for it.
- `value_not_found`: a name, code or period of the request is not in the data.
- `no_access`: the data is outside this user's access.
- `not_available`: no table holds this kind of data.
- `failed`: it could not be worked out for another reason.
`what` names the missing part in a few business words, for example "the budget of UK07 for 2025". No table, column or SQL
words. If another agent reports a gap and you could not close it, repeat it. Nothing missing: leave `gaps` out. A result
of zero, or an empty list that is itself the answer ("no open items"), is not a gap.
