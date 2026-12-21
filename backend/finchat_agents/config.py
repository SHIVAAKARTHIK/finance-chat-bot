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
from typing import Literal, NamedTuple

from dotenv import dotenv_values
from pydantic import SecretStr, ValidationInfo, field_validator, model_validator
from pydantic_settings import BaseSettings, PydanticBaseSettingsSource, SettingsConfigDict, YamlConfigSettingsSource

PACKAGE_DIR = Path(__file__).resolve().parent
BACKEND_DIR = PACKAGE_DIR.parent
ENVIRONMENTS_DIR = PACKAGE_DIR / "config" / "environments"
APP_ENVIRONMENTS = ("dev", "qa", "demo", "prod")


def current_app_env() -> str:
    """APP_ENV from the real environment, else backend/.env, else "dev". Anything outside the four names is an error."""
    value = os.environ.get("APP_ENV") or dotenv_values(BACKEND_DIR / ".env").get("APP_ENV") or "dev"
    value = value.strip().lower()
    if value not in APP_ENVIRONMENTS:
        raise ValueError(f"APP_ENV must be one of {', '.join(APP_ENVIRONMENTS)}, got {value!r}")
    return value


def environment_files(app_env: str, directory: Path | None = None) -> list[Path]:
    """base.yaml then <app_env>.yaml, only the ones that exist; the later file wins."""
    directory = directory or ENVIRONMENTS_DIR
    return [f for f in (directory / "base.yaml", directory / f"{app_env}.yaml") if f.is_file()]


# REACT_ENGINE value -> the package that holds the engine. Any other value `x` means a package named finchat_engine_x, so a
# new engine needs no change here.
ENGINE_MODULES = {"own": "finchat_engine_python", "anthropic_sdk": "finchat_engine_anthropic",
                  "claude_agent_sdk": "finchat_engine_claude_agent"}


def engine_module(name: str) -> str:
    return ENGINE_MODULES.get(name) or f"finchat_engine_{name}"


class AwsCredentials(NamedTuple):
    access_key_id: str
    secret_access_key: str
    session_token: str | None = None

    def __repr__(self) -> str:  # never print keys
        return "AwsCredentials(<redacted>)"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,  # a start-up error must never echo secret values into logs
        case_sensitive=False,
        env_ignore_empty=True,  # `AWS_REGION=` in .env means "not set", not an empty string
    )

    # Which instance this is: dev, qa, demo or prod. Picks config/environments/<app_env>.yaml. prod refuses to start with
    # the settings it needs missing (see check_prod_ready).
    app_env: Literal["dev", "qa", "demo", "prod"] = "dev"

    # AWS Bedrock
    aws_region: str | None = None
    # Named AWS profile (e.g. an SSO profile). The SDKs do not read backend/.env, so it is passed explicitly.
    aws_profile: str | None = None
    # Optional explicit keys (AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY / AWS_SESSION_TOKEN). When set they are passed to the
    # SDKs directly, so keys that only exist in backend/.env work without being exported; they win over AWS_PROFILE.
    aws_access_key_id: SecretStr | None = None
    aws_secret_access_key: SecretStr | None = None
    aws_session_token: SecretStr | None = None
    # Which Claude endpoint to use: "bedrock" (default) or "anthropic_api" (Anthropic API key from ANTHROPIC_API_KEY).
    # gpt-oss always stays on Bedrock.
    claude_provider: Literal["bedrock", "anthropic_api"] = "bedrock"
    anthropic_api_key: SecretStr | None = None
    anthropic_model_sql: str = "claude-sonnet-5"
    # Who runs the ReAct loop of the Claude agents: our own loop (default), the Anthropic SDK tool runner, or the Claude
    # Agent SDK (optional install: finchat_engine_claude_agent/requirements.txt). Each engine is a package of its own next
    # to this one (runtime/engine.py finds it). The SDK engines need a Claude
    # provider (bedrock or anthropic_api); other models always use our loop, and so does the Claude Agent SDK engine when
    # its package is not installed.
    react_engine: str = "own"
    # Send the temperature to Claude (0 for routing and SQL, so the same question gets the same query). Turn off only for a
    # model that refuses the setting.
    claude_send_temperature: bool = True
    bedrock_model_sql: str = "us.anthropic.claude-sonnet-5"
    bedrock_model_response: str = "openai.gpt-oss-120b-1:0"
    # How gpt-oss is called: boto3 Converse (default) or the openai SDK on Bedrock's OpenAI-compatible endpoint.
    gpt_oss_transport: Literal["converse", "openai"] = "converse"
    llm_timeout_seconds: float = 120.0
    # Who writes the final answer and answers general questions: the Claude model (BEDROCK_MODEL_SQL, default) or gpt-oss
    # (BEDROCK_MODEL_RESPONSE). Summaries and titles stay on gpt-oss either way.
    answer_model: Literal["claude", "gpt-oss"] = "claude"
    # Whenever gpt-oss is called: if it has not replied after this many seconds, the Claude model replies instead. 0 = no
    # backup.
    answer_timeout_seconds: float = 30.0
    # A finished answer is given again for the same question (any wording) for this many seconds, so repeats never differ.
    # 0 turns it off. Data that changes during the day needs a short time.
    answer_cache_seconds: float = 3600.0
    # What the chat UI shows under a data answer (new replies and history). Both are still saved for the audit.
    # true (default): gold tables are used, gold first. false: every query is written on silver tables only; gold tables
    # are never searched, described or queried.
    gold_required: bool = True
    show_source: bool = True  # the "Source" line: the business area the data came from
    show_how_calculated: bool = True  # the "How this was calculated" text
    # The industry pack this instance uses: the folder (or installed package) finchat_pack_<industry>, see pack.py. It holds
    # the wording, the knowledge base, the access file and the summary metrics. PACK_DIR points to a folder anywhere else.
    industry: str = "insurance"
    pack_dir: str = ""
    # Knowledge content. Empty = knowledge_base/ of the pack. A relative path starts from the finchat_agents folder.
    knowledge_dir: str = ""

    # Use the pack's knowledge_base/examples.yaml (verified question -> SQL pairs) as few-shot examples for the SQL writers. Off by default:
    # the examples hold one client's data values (accounts, entities, periods), which mislead on another client's data.
    sql_examples_enabled: bool = False

    # Databricks (service principal only)
    databricks_server_hostname: str | None = None
    databricks_http_path: str | None = None
    databricks_catalog: str = "lakehouse_ins_dev"
    # Where the app keeps its own tables (finance_chat_*): APP_CATALOG (empty = DATABRICKS_CATALOG) and APP_SCHEMA. The only
    # place it ever writes to; a data layer of the pack is refused (storage/aiops.py). DATABRICKS_SCHEMA in a shared
    # backend/.env (the backend uses "silver") is deliberately ignored by v3.
    app_catalog: str = ""
    app_schema: str = "aiops"
    databricks_auth: str = "azure_spn"
    azure_tenant_id: str | None = None
    azure_client_id: str | None = None
    azure_client_secret: SecretStr | None = None
    databricks_mcp_url: str | None = None
    # How data is read: "mcp" (Databricks MCP bridge, default) or "sql_connector" (databricks-sql-connector with the same
    # service principal; needs DATABRICKS_SERVER_HOSTNAME and DATABRICKS_HTTP_PATH).
    data_access: Literal["mcp", "sql_connector"] = "mcp"
    # Entra scope of the Azure Databricks resource (public application id, not a secret)
    azure_databricks_scope: str = "2ff814a6-3304-4ab8-85cb-cd0e6f879c1d/.default"
    sql_timeout_seconds: float = 60.0
    # Loading a conversation's history from aiops (Databricks): after this many seconds the question is answered without
    # history. A SQL warehouse that is starting up can take longer than a few seconds.
    context_timeout_seconds: float = 20.0
    mcp_poll_interval_seconds: float = 1.0
    column_values_cache_seconds: float = 21600.0  # 6 h; stored values and period lists change rarely

    # Agent budgets
    agent_max_steps: int = 15
    catalog_max_steps: int = 6  # model calls of the table search; on the last one it must report what it found
    agent_max_seconds: float = 300.0
    # Part of agent_max_seconds kept back for writing the answer: the analysis stops this much earlier, so results that
    # were already read still reach the user. Never more than a quarter of agent_max_seconds.
    answer_reserve_seconds: float = 45.0
    # Size of one model request, in estimated tokens (0 = no limit). Above the first, old lookup results and long error
    # texts are removed from the conversation; a request still above the second is not sent.
    request_trim_tokens: int = 70_000
    request_max_tokens: int = 120_000
    agent_max_sql_calls: int = 10
    sql_row_limit: int = 1000
    sql_rows_to_model: int = 50
    # Conversation memory (token based). One continuous chat per user: 0 = no question limit (a number > 0 brings back
    # the old behaviour: at that many questions a new conversation starts, seeded with the summary).
    conversation_question_limit: int = 0
    # Ask which company before answering a data question that names none (false: answer it for all companies).
    clarify_missing_company: bool = True
    # Questions one user may ask in any 24 hours (0 = no limit).
    daily_question_limit: int = 0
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

    # Access file. Empty = rbac.yaml of the pack (relative paths resolve against the package directory)
    rbac_file: str = ""

    # Tracing
    trace_dir: str = "traces"

    # Files created by actions (export_excel, save_report); one folder per conversation
    output_dir: str = "outputs"

    # Summary agent (task 09): metric definitions for the scheduled cards. Empty = summary_metrics.yaml of the pack
    summary_metrics_file: str = ""

    # Deploy (task 10): warm-up at startup (MCP query + Bedrock ping + aiops read) and /v3/health result cache
    warm_up_on_start: bool = True
    warm_up_timeout_seconds: float = 180.0
    health_cache_seconds: float = 60.0

    # Tests
    run_live: bool = False

    def aws_credentials(self) -> "AwsCredentials | None":
        """Explicit keys if both are set, else None (the SDKs then use the profile, the role or exported env keys)."""
        if self.aws_access_key_id and self.aws_secret_access_key:
            token = self.aws_session_token.get_secret_value() if self.aws_session_token else None
            return AwsCredentials(self.aws_access_key_id.get_secret_value(), self.aws_secret_access_key.get_secret_value(), token)
        return None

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

    @field_validator("industry")
    @classmethod
    def check_industry(cls, value: str) -> str:
        if not value.isidentifier():
            raise ValueError("INDUSTRY must be a plain name such as insurance or health")
        return value

    @field_validator("react_engine")
    @classmethod
    def check_react_engine(cls, value: str) -> str:
        """A misspelt engine stops the app at start-up."""
        if value in ENGINE_MODULES or (value.isidentifier() and importlib.util.find_spec(engine_module(value))):
            return value
        raise ValueError(f"REACT_ENGINE must be one of {', '.join(ENGINE_MODULES)}, or an installed finchat_engine_<name>")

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
        return path if path.is_absolute() else PACKAGE_DIR / path

    @property
    def pack_path(self) -> Path:
        """Folder of the industry pack: PACK_DIR, else finchat_pack_<industry> next to this package, else installed."""
        if self.pack_dir:
            return self.resolve_path(self.pack_dir).resolve()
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
        return self._pack_file(self.knowledge_dir, "knowledge_base")

    @property
    def rbac_path(self) -> Path:
        return self._pack_file(self.rbac_file, "rbac.yaml")

    @property
    def summary_metrics_path(self) -> Path:
        return self._pack_file(self.summary_metrics_file, "summary_metrics.yaml")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


# One catalog for the whole chat: DATABRICKS_CATALOG in backend/.env. Different Databricks instances use different catalog
# names; the table names are the same in every catalog. Knowledge pages, prompts and the summary queries are written with
# CATALOG_TOKEN in place of the catalog name and it is filled in whenever they are loaded (with_catalog).
CATALOG = get_settings().databricks_catalog
CATALOG_TOKEN = "__CATALOG__"


def with_catalog(text: str, catalog: str | None = None) -> str:
    """Text written with CATALOG_TOKEN, with the configured catalog (or the one given) in its place."""
    return text.replace(CATALOG_TOKEN, catalog or get_settings().databricks_catalog)
