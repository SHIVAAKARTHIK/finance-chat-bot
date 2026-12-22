# Industry pack (company laptop)

The knowledge base goes into its own folder, later its own repository: `finchat_knowledge/insurance/`.

Do this after `kit_split.md`. Tell the team: `config.py`, `knowledge/loader.py` and the prompts change.

1. Create `backend/finchat_pack_insurance/`. Copy from this repo: `pack.yaml`, `__init__.py`, `pyproject.toml`,
   `requirements.txt`, `README.md`. Copy `finchat_agents/pack.py` and `tests/test_pack.py` as well (all new files).
2. Move the company's own files, do not paste ours over them (they hold real users and newer pages):
   - `finchat_agents/knowledge/` content (all but `.py`) or `knowledge_base/` -> `finchat_knowledge/insurance/`
   - `finchat_agents/config/rbac.v3.yaml` -> `finchat_pack_insurance/rbac.yaml`
   - `finchat_agents/config/summary_metrics.yaml` -> `finchat_knowledge/insurance/summary_metrics.yaml`
   - copy from this repo: `finchat_knowledge/README.md`, `azure-pipelines.yml` and `insurance/VERSION`
3. **Remove `RBAC_FILE`, `KNOWLEDGE_DIR` and `SUMMARY_METRICS_FILE` from `.env` and App Service** if they hold the old paths.
   They win over the new places, and the old files are gone.
4. Copilot prompt (attach our `config.py`, `pack.py` and `agents/prompts/` for reference):

   > Read finchat_agents/pack.py and text2sql_kit/config.py (Layers and Entity are there). In config.py add industry, pack_dir, pack_path, knowledge_path, rbac_path and
   > summary_metrics_path as in the attached file, and make knowledge_dir, rbac_file and summary_metrics_file default to "".
   > Use those paths in knowledge/loader.py, api/app.py, summary/run.py and deploy/uc_grants.py. In agents/prompts/*.md
   > replace only the industry words with the __PACK_...__ words used in the attached prompts, and keep every other difference
   > that is in our version. load_prompt must call with_pack. In guardrails/replies.py, agents/greeting.py, agents/tidy.py,
   > agents/supervisor.py, agents/specialists.py, agents/orchestrator.py, tools/actions.py and
   > guardrails/output_checks/filters.py, integration/stream.py and integration/backend.py take the industry wording from get_pack().
   > guardrails/loader.py runs with_pack over the values, lists, notes and pack texts; guardrails/overrides/*.md use the __PACK_...__ words.
   > No industry word may stay in a prompt, a guardrail text or the code: the two tests test_the_prompts_name_no_industry_themselves
   > and test_the_code_names_no_industry_itself check this. Show the diff.

   In the real `guardrail.yaml` write `__PACK_SUBJECT__` in `APPROVED_DOMAIN` and `__PACK_AREA__` in the two messages. Its topic lists stay typed
   out: they belong to that one instance. The guardrail owner approves the change.

5. Second Copilot prompt, for layers, app tables and the company question (attach our versions of the files it names):

   > In pack.py, Layers and Entity describe the table layers and what the data is split by. Use them as in the attached files:
   > knowledge/loader.py, knowledge/models.py, knowledge/concept_map.py, knowledge/generator.py, knowledge/review.py,
   > tools/catalog.py, tools/sql_guard.py and guardrails/output_checks/filters.py take layer names from the pack;
   > agents/clarify.py, agents/supervisor.py, agents/orchestrator.py, memory/user_memory.py, memory/filters.py and
   > tools/resolve.py take the word "company" from it; storage/aiops.py and storage/summary_store.py take the location from
   > APP_CATALOG and APP_SCHEMA. Keep the check that only finance_chat_* tables in that schema are written. Show the diff.

   The defaults keep today's behaviour: no new App Service setting is needed for insurance.
6. Deploy `finchat_pack_insurance` and `finchat_knowledge/insurance` next to `finchat_agents`. Without it the app stops at start-up and says so.
