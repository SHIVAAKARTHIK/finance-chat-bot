"""Settings for finchat_agents, read from environment variables (and backend/.env if present).

Names follow config/.env.example. Secrets are only ever read from the environment; never log Settings.

Where a value comes from, highest first:
  1. real environment variables (on Azure App Service, Key Vault references arrive here as ordinary variables)
  2. backend/.env (local development only)
  3. config/environments/<APP_ENV>.yaml   (APP_ENV = dev | qa | demo | prod; default dev)
  4. config/environments/base.yaml
  5. defaults in this file
The YAML files hold settings that are not secret. Secrets never go in YAML.
"""
from __future__ import annotations

import importlib.util
import os
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from dotenv import dotenv_values
from pydantic import Field, ValidationInfo, field_validator, model_validator
from text2sql_kit.config import CATALOG_TOKEN, ENGINE_MODULES, AwsCredentials, KitSettings, engine_module, with_catalog  # noqa: F401
from pydantic_settings import BaseSettings, PydanticBaseSettingsSource, SettingsConfigDict, YamlConfigSettingsSource

PACKAGE_DIR = Path(__file__).resolve().parent
BACKEND_DIR = PACKAGE_DIR.parent


def is_installed(package: Path = PACKAGE_DIR) -> bool:
    """True when this package was installed with pip, False when it runs from its folder in the repository."""
    return bool({"site-packages", "dist-packages"} & set(package.parts))


def app_folder(package: Path = PACKAGE_DIR) -> Path | None:
    """The folder of the running app, for everything that is not code: .env, config/environments, guardrails, traces, outputs.
    FINCHAT_HOME, else the working folder when this package is installed: Python's library folder can be read-only and is replaced by
    every update. None = run from the repository, where these files are next to the code."""
    if os.environ.get("FINCHAT_HOME"):
        return Path(os.environ["FINCHAT_HOME"]).resolve()
    return Path.cwd() if is_installed(package) else None


APP_DIR = app_folder()
BASE_DIR = APP_DIR or PACKAGE_DIR  # relative paths in settings start here
ENV_FILE = (APP_DIR or BACKEND_DIR) / ".env"
ENVIRONMENTS_DIR = BASE_DIR / "config" / "environments"
APP_ENVIRONMENTS = ("dev", "qa", "demo", "prod")


def current_app_env() -> str:
    """APP_ENV from the real environment, else backend/.env, else "dev". Anything outside the four names is an error."""
    value = os.environ.get("APP_ENV") or dotenv_values(ENV_FILE).get("APP_ENV") or "dev"
    value = value.strip().lower()
    if value not in APP_ENVIRONMENTS:
        raise ValueError(f"APP_ENV must be one of {', '.join(APP_ENVIRONMENTS)}, got {value!r}")
    return value


def environment_files(app_env: str, directory: Path | None = None) -> list[Path]:
    """base.yaml then <app_env>.yaml, only the ones that exist; the later file wins."""
    directory = directory or ENVIRONMENTS_DIR
    return [f for f in (directory / "base.yaml", directory / f"{app_env}.yaml") if f.is_file()]


class Settings(KitSettings):
    """The kit's settings (models, engines, Databricks, limits: text2sql_kit/config.py) plus the chatbot's own."""

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,  # a start-up error must never echo secret values into logs
        protected_namespaces=("model_validate", "model_dump", "settings_customise_sources"),  # older pydantic-settings warn about model_*
        case_sensitive=False,
        env_ignore_empty=True,  # `AWS_REGION=` in .env means "not set", not an empty string
    )

    # Which instance this is: dev, qa, demo or prod. Picks config/environments/<app_env>.yaml. prod refuses to start with
    # the settings it needs missing (see check_prod_ready).
    app_env: Literal["dev", "qa", "demo", "prod"] = "dev"

    # With gold switched off: a simple question whose silver tables have no approved join between them skips the fast path and
    # goes to the longer route at once.
    fast_path_needs_joins: bool = True
    # Complex questions go to one agent that has the data tools itself, instead of the supervisor and its agents
    # (agents/deep_analysis.py). Works with every REACT_ENGINE. Simple questions keep the fast path. Off until a comparison
    # shows it answers better.
    deep_analysis: bool = False
    deep_analysis_max_steps: int = 25  # its model calls per question; the time and SQL limits are the same as before
    # Who writes the final answer and answers general questions: the Claude model (BEDROCK_MODEL_SQL, default) or gpt-oss
    # (BEDROCK_MODEL_RESPONSE). Summaries and titles stay on gpt-oss either way.
    answer_model: Literal["claude", "gpt-oss"] = "claude"
    # Whenever gpt-oss is called: if it has not replied after this many seconds, the Claude model replies instead. 0 = no
    # backup.
    answer_timeout_seconds: float = 30.0
    # A finished answer is given again for the same question (any wording) for this many seconds, so repeats never differ.
    # 0 turns it off. Data that changes during the day needs a short time.
    answer_cache_seconds: float = 3600.0
    # The same question asked again in the same chat within so many minutes usually means doubt: it is worked out again instead of
    # given from the cache (0 = off).
    answer_cache_reask_minutes: float = Field(default=0.0, ge=0)
    # The analyst agent: at most this many tasks for the SQL agent in one analysis (0 = no limit), and whether tasks it asks for
    # together run together. One at a time puts less load on the SQL warehouse and takes longer.
    analyst_max_sql_tasks: int = Field(default=0, ge=0)
    analyst_parallel_tasks_enabled: bool = True
    # Store with every question which prompts, knowledge and guardrails were in use (versions.py).
    record_versions_enabled: bool = False
    show_source: bool = True  # the "Source" line: the business area the data came from
    show_how_calculated: bool = True  # the "How this was calculated" text
    # The industry pack this instance uses: the folder (or installed package) finchat_pack_<industry>, see pack.py. It holds
    # the wording and the access file. PACK_DIR points to a folder anywhere else. The knowledge base (table pages, joins, rules,
    # summary metrics) has a repository of its own: finchat_knowledge/<industry> next to this package, or KNOWLEDGE_DIR.
    industry: str = "insurance"
    pack_dir: str = ""
    databricks_catalog: str = "lakehouse_ins_dev"
    # A code for the client this instance serves, on evaluation results (never the client's name). Empty = none.
    client_code: str = ""
    # Where the app keeps its own tables (finance_chat_*): APP_CATALOG (empty = DATABRICKS_CATALOG) and APP_SCHEMA. The only
    # place it ever writes to; a data layer of the pack is refused (storage/aiops.py). DATABRICKS_SCHEMA in a shared
    # backend/.env (the backend uses "silver") is deliberately ignored by v3.
    app_catalog: str = ""
    app_schema: str = "aiops"
    # Loading a conversation's history from aiops (Databricks): after this many seconds the question is answered without
    # history. A SQL warehouse that is starting up can take longer than a few seconds.
    context_timeout_seconds: float = 20.0
    # When a question clearly names its data, the table plan is made in code instead of by the catalog agent (agents/table_plan.py).
    catalog_plan_in_code_enabled: bool = False
    # The SQL agent gets the table plan as it was written, not only what the lead agent repeats of it.
    catalog_plan_handoff_enabled: bool = False
    catalog_max_steps: int = 6  # model calls of the table search; on the last one it must report what it found
    # Part of agent_max_seconds kept back for writing the answer: the analysis stops this much earlier, so results that
    # were already read still reach the user. Never more than a quarter of agent_max_seconds.
    answer_reserve_seconds: float = 45.0
    # Conversation memory (token based). One continuous chat per user: 0 = no question limit (a number > 0 brings back
    # the old behaviour: at that many questions a new conversation starts, seeded with the summary).
    conversation_question_limit: int = 0
    # Ask which company before answering a data question that names none (false: answer it for all companies).
    clarify_missing_company: bool = True
    # Questions one user may ask in any 24 hours (0 = no limit).
    daily_question_limit: int = 0
    # Chat memory, one switch each. Off: every question is answered on its own and no summary is written, so follow-ups ("and
    # last year?") and replies to a question of the assistant are not understood. The history stays stored and visible.
    conversation_history_enabled: bool = True
    # Earlier answers, except the last one, are shown to the agents shortened to TURN_DIGEST_CHARS, and figures of earlier
    # answers are marked as old: the agents query again instead of repeating them.
    turn_digest_enabled: bool = False
    turn_digest_chars: int = Field(default=300, ge=50)
    # Every figure in the rolling summary names the turn it comes from and is marked "for reference only"; figures that were
    # corrected later, or that name no turn, are left out.
    summary_provenance_enabled: bool = False
    # A copy of the running chats in this process, kept for so many minutes. It fills in what the database does not have yet (answers
    # are saved in the background) or cannot give in time. The database stays the source, so several instances can run.
    conversation_memory_enabled: bool = False
    conversation_memory_minutes: float = Field(default=30.0, gt=0)
    # After so many minutes without a question a chat starts fresh: earlier questions stay visible but are not used (0 = never).
    conversation_idle_minutes: float = Field(default=0.0, ge=0)
    # A short follow-up that changes only the period or the company ("and for Feb 25?") is turned into a full question by code
    # (agents/followup.py). Every other follow-up is still rewritten by the lead agent.
    topic_followups_enabled: bool = False
    # Say in the prompts which limits the code enforces (agents/policy.py).
    shared_policy_enabled: bool = False
    # The chat can be switched off: with the setting (needs a restart), or at once by creating the file (api/chat_switch.py).
    chat_enabled: bool = True
    chat_kill_switch_file: str = ""
    # Checks on the answer, one switch each (agents/answer_checks.py, agents/number_refs.py).
    # The writer names a result cell and code fills in the exact value, instead of the model typing the figure.
    number_placeholders_enabled: bool = False
    # A number must come from a result the answer cites, not from any query of the question. Calculations always count.
    cited_numbers_enforce_enabled: bool = False
    # The agents name what they could not find, by kind. With the check on (it includes the first switch), an "answered"
    # result that has gaps becomes "partial" and says what is missing.
    typed_gaps_enabled: bool = False
    gap_check_enabled: bool = False
    # A note when two cited results from different sources, with the same columns and filters, give different figures.
    disagreement_flags_enabled: bool = False
    # verified_pattern, checked or unverified on every answer that used data. verified_pattern needs SQL_EXAMPLES_ENABLED.
    trust_label_enabled: bool = False
    # "Data as of <date>" under an answer: the oldest last write of the tables it used, looked up again after so many seconds.
    data_as_of_enabled: bool = False
    data_as_of_cache_seconds: float = Field(default=600.0, ge=0)
    # Recent turns shown word for word to the agents: the newest turns that fit this many tokens (about 4 characters each).
    history_token_budget: int = 3000
    # The rolling summary is rewritten when the turns not yet in it pass this many tokens.
    summary_token_threshold: int = 3000

    # /v3 routes take the caller from the app's verified login (`identity=`). true = also accept user_id / groups from the
    # request: ONLY for local testing, because anyone who can reach the port could then act as any user.
    allow_request_identity: bool = False

    # Company guardrails: pack text and project values are read from this folder (not part of the repository).
    # With guardrails enabled the app does not start if the folder is missing or incomplete.
    guardrails_enabled: bool = True
    guardrails_dir: str = "guardrails"
    # Optional AWS Bedrock Guardrail applied to questions and answers (created by the AWS team). Both or neither.
    bedrock_guardrail_id: str | None = None
    bedrock_guardrail_version: str | None = None

    # Tracing
    trace_dir: str = "traces"

    # Files created by actions (export_excel, save_report); one folder per conversation
    output_dir: str = "outputs"

    # Summary agent (task 09): metric definitions for the scheduled cards. Empty = summary_metrics.yaml of the knowledge base
    summary_metrics_file: str = ""
    # Start that job every day inside the app (summary/schedule.py). Several instances: one of them does it. Off = start it by hand
    # or from outside with `python -m finchat_agents.summary.run --trigger schedule`.
    summary_schedule_enabled: bool = False
    summary_schedule_time: str = "07:00"  # 24-hour HH:MM in the time zone below
    summary_schedule_timezone: str = "Asia/Kolkata"

    # Deploy (task 10): warm-up at startup (MCP query + Bedrock ping + aiops read) and /v3/health result cache
    warm_up_on_start: bool = True
    warm_up_timeout_seconds: float = 180.0
    health_cache_seconds: float = 60.0

    # Tests
    run_live: bool = False

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        yaml_settings = YamlConfigSettingsSource(
            settings_cls, yaml_file=environment_files(current_app_env()), yaml_file_encoding="utf-8"
        )
        return init_settings, env_settings, dotenv_settings, yaml_settings, file_secret_settings

    @field_validator("app_catalog", "app_schema")
    @classmethod
    def check_app_location(cls, value: str, info: ValidationInfo) -> str:
        if (value or info.field_name == "app_schema") and not re.fullmatch(r"[A-Za-z]\w*", value):
            raise ValueError("APP_CATALOG and APP_SCHEMA must be plain names")
        return value

    @field_validator("summary_schedule_time", mode="before")
    @classmethod
    def check_schedule_time(cls, value: Any) -> str:
        if isinstance(value, int) and not isinstance(value, bool):  # YAML reads an unquoted 17:30 as the number 1050
            value = f"{value // 60:02d}:{value % 60:02d}"
        if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", str(value)):
            raise ValueError("SUMMARY_SCHEDULE_TIME must be a 24-hour time such as 07:00")
        return str(value)

    @field_validator("summary_schedule_timezone")
    @classmethod
    def check_schedule_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ValueError, OSError, ZoneInfoNotFoundError) as exc:
            raise ValueError("SUMMARY_SCHEDULE_TIMEZONE must be a time zone name such as Asia/Kolkata or UTC") from exc
        return value

    @field_validator("industry")
    @classmethod
    def check_industry(cls, value: str) -> str:
        if not value.isidentifier():
            raise ValueError("INDUSTRY must be a plain name such as insurance or health")
        return value

    @model_validator(mode="after")
    def check_prod_ready(self) -> "Settings":
        """In prod a missing setting stops the app at start-up instead of failing on the first question."""
        if self.app_env != "prod":
            return self
        missing: list[str] = []
        if self.data_access == "mcp":
            if not self.databricks_mcp_url:
                missing.append("databricks_mcp_url")
        else:
            missing += [n for n in ("databricks_server_hostname", "databricks_http_path") if not getattr(self, n)]
        if self.databricks_auth == "azure_spn":
            missing += [n for n in ("azure_tenant_id", "azure_client_id", "azure_client_secret") if not getattr(self, n)]
        if self.claude_provider == "anthropic_api" and not self.anthropic_api_key:
            missing.append("anthropic_api_key")
        if missing:
            raise ValueError("APP_ENV=prod but these settings are missing: " + ", ".join(missing).upper())
        return self

    def resolve_path(self, value: str) -> Path:
        path = Path(value)
        return path if path.is_absolute() else BASE_DIR / path

    @property
    def pack_path(self) -> Path:
        """Folder of the industry's content: PACK_DIR, else industries/<industry> in this package (an industry branch), else
        finchat_pack_<industry> next to this package, else installed."""
        if self.pack_dir:
            return self.resolve_path(self.pack_dir).resolve()
        inside = PACKAGE_DIR / "industries" / self.industry
        if (inside / "pack.yaml").is_file():
            return inside
        name = f"finchat_pack_{self.industry}"
        beside = PACKAGE_DIR.parent / name
        if not beside.is_dir():
            spec = importlib.util.find_spec(name)
            if spec and spec.submodule_search_locations:
                return Path(list(spec.submodule_search_locations)[0]).resolve()
        return beside

    def _pack_file(self, value: str, default: str) -> Path:
        return self.resolve_path(value).resolve() if value else self.pack_path / default

    @property
    def knowledge_path(self) -> Path:
        """KNOWLEDGE_DIR, else finchat_knowledge/<industry> (or finchat-knowledge) next to this package. A pack that holds its own
        knowledge_base/ also works; with PACK_DIR it is the only place looked in, so one industry's wording never meets another's tables."""
        if self.knowledge_dir:
            return self.resolve_path(self.knowledge_dir).resolve()
        own = self.pack_path / "knowledge_base"
        beside = [PACKAGE_DIR.parent / name / self.industry for name in ("finchat_knowledge", "finchat-knowledge")]
        shared = next((path for path in beside if path.is_dir()), beside[0])
        if self.pack_dir:
            return own
        if not any(own.glob("tables/*.md")):  # an empty folder can stay behind after the files moved
            return shared
        if shared.is_dir():
            raise ValueError(f"two knowledge bases: {own} and {shared}. Remove the old one, or set KNOWLEDGE_DIR")
        return own

    @property
    def value_index_path(self) -> Path | None:
        return self.resolve_path(self.value_index_file).resolve() if self.value_index_file else None

    @property
    def rbac_path(self) -> Path:
        return self._pack_file(self.rbac_file, "rbac.yaml")

    @property
    def summary_metrics_path(self) -> Path:
        beside = self.knowledge_path / "summary_metrics.yaml"
        return beside if not self.summary_metrics_file and beside.is_file() else self._pack_file(self.summary_metrics_file, "summary_metrics.yaml")

    @property
    def knowledge_version(self) -> str:
        """The VERSION file of the knowledge base, empty when it has none."""
        file = self.knowledge_path / "VERSION"
        return file.read_text(encoding="utf-8").strip() if file.is_file() else ""


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
