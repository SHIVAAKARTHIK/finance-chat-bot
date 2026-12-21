# Deep analysis

One agent with the data tools in its own hands answers complex questions, instead of the supervisor handing work to other
agents. Off by default. Simple questions, general questions and workflows are unchanged.

| Setting | Value to try | What it does |
|---|---|---|
| `DEEP_ANALYSIS` | `true` | complex questions go to the analysis agent |

It runs on any `REACT_ENGINE`. Compare it with the normal route on 15 to 20 complex questions before switching it on:

```powershell
$env:RUN_LIVE='1'; $env:DEEP_ANALYSIS='true'; .venv\Scripts\python -m finchat_agents.eval.run --repeat 2
```

The report holds company data: share it only with people allowed to see it.
