# Allow insurance questions as well as finance (copy to the company laptop)

> **Do not use this any more.** It types "insurance" into the shared prompts, so every new industry means changing them all again.
> Use step 4 of `industry_pack.md`: the words then live in `pack.yaml` only. Kept to show which places are affected.

Problem: "What policies are expiring in the next 6 months and what are the projected renewals?" got "I can only help with
finance questions", because every scope text said finance only.

> In this repo the wording now lives in `finchat_pack_insurance/pack.yaml` (see `industry_pack.md`). The steps below are for the
> company repo while it has no pack yet.

## 1. Check guardrail.yaml first

`guardrails/guardrail.yaml` is only on the laptop and wins over the defaults in the code. If it still says finance only,
the question may stay blocked whatever else you change. Update these values (wording: see `guardrail.yaml.example`):

- `APPROVED_DOMAIN`
- `IN_SCOPE_TOPICS`
- `OUT_OF_SCOPE_MESSAGE` and `CONFIDENTIALITY_MESSAGE`
- `LIST_ALL_APPROVED_DOMAIN_TOPICS`: add insurance business topics

This widens what the assistant may talk about, so the guardrail owner should approve it.

## 2. Copilot prompt

```text
In backend/finchat_agents, the assistant must accept insurance business questions as well as finance and accounting.
Change wording only: no logic, no function or field names (keep `finance_part`), nothing outside these files.

1. agents/prompts/input_guard.md
   - Wherever the scope is "finance or accounting", make it "finance, accounting or insurance".
   - Under "## Judging" add this bullet:
     - Questions about the insurance business are `allow`: policies, renewals, expiries, premiums, claims, commissions,
       brokers, underwriting, reinsurance, reserves and loss ratios. This holds even when you doubt that the data
       exists: a later step checks that and says so. Advice on the person's own insurance ("which car insurance should
       I buy") is `out_of_scope`.
2. agents/prompts/supervisor.md
   - Same scope wording change, including ask_knowledge_agent and the mixed-message rule.
   - Just before the `simple_data` bullet add:
     A question about the company's insurance business (policies, renewals, expiries, premiums, claims, commissions) is
     a data request, never `out_of_scope`. If no data holds it, say so; never give a forecast or projection that no
     data or agreed definition supports.
3. agents/prompts/knowledge.md: the scope becomes finance, accounting and insurance.
4. agents/specialists.py and agents/supervisor.py: the same wording in the tool descriptions only.
5. guardrails/replies.py: the default replies say "finance and insurance".
6. agents/greeting.py: the greeting, thanks and goodbye replies say "finance and insurance".
7. guardrails/overrides/40_disallowed_capabilities.md and 50_grounded_answering.md: "finance" ideas/questions/knowledge
   become "finance and insurance".

Keep blocked: personal insurance advice, medical and legal advice, sport, travel, news, coding, questions about the
assistant itself, and data pipelines. Update tests that check the old text. Show me the diff before you finish.
```

## 3. Try these after a restart

| Question | Expected |
|---|---|
| What policies are expiring in the next 6 months? | Says plainly that the data is not available (it may first ask which company) |
| What is our earned premium this year? | Normal data answer |
| What is a loss ratio? | General knowledge answer |
| Which car insurance should I buy? | Refused |
| Who won the cricket yesterday? | Refused |
