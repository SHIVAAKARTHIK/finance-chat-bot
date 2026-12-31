"""Settings of the kit, and how a project gives it its own.

A project calls `use_settings` before it imports anything else of the kit:

    from text2sql_kit.config import KitSettings, DataProfile, Layers, Entity, use_settings
    use_settings(KitSettings(knowledge_dir="my_knowledge", databricks_catalog="sales"),
                 DataProfile(layers=Layers(detail="silver", business="gold"), entity=Entity(one="shop", many="shops")))

Without it the settings come from environment variables and `.env`, with the defaults below. A project with settings of its own
subclasses KitSettings. Secrets are only ever read from the environment; never log settings.
"""
from __future__ import annotations

import importlib.util
import re
import sys
from collections.abc import Callable
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal, NamedTuple

from pydantic import BaseModel, ConfigDict, Field, PositiveInt, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# REACT_ENGINE value -> the module that holds the engine. Any other value `x` means a package named text2sql_engine_x, so a new
# engine can also live outside the kit.
ENGINE_MODULES = {"own": "text2sql_kit.engines.python_loop", "anthropic_sdk": "text2sql_kit.engines.anthropic_sdk",
                  "claude_agent_sdk": "text2sql_kit.engines.claude_agent"}


# settings that are read from RunContext.extras while a question is answered
RUN_OPTIONS = ("react_engine", "untrusted_data_envelope_enabled", "question_last_enabled")


def engine_module(name: str) -> str:
    return ENGINE_MODULES.get(name) or f"text2sql_engine_{name}"


class AwsCredentials(NamedTuple):
    access_key_id: str
    secret_access_key: str
    session_token: str | None = None

    def __repr__(self) -> str:  # never print keys
        return "AwsCredentials(<redacted>)"


class KitSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,  # a start-up error must never echo secret values into logs
        protected_namespaces=("model_validate", "model_dump", "settings_customise_sources"),  # older pydantic-settings warn about model_*
        case_sensitive=False,
        env_ignore_empty=True,  # `AWS_REGION=` in .env means "not set", not an empty string
    )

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
    # Who runs the ReAct loop of the Claude agents: our own loop (default), the Anthropic SDK tool runner, or another
    # installed engine. Each engine is one file in engines/. The SDK engines need a Claude
    # provider (bedrock or anthropic_api); other models always use our loop, and so does an engine whose
    # package is not installed.
    react_engine: str = "own"
    # Send the temperature to Claude (0 for routing and SQL, so the same question gets the same query). Turn off only for a
    # model that refuses the setting.
    claude_send_temperature: bool = True
    bedrock_model_sql: str = "us.anthropic.claude-sonnet-5"
    bedrock_model_response: str = "openai.gpt-oss-120b-1:0"
    # How gpt-oss is called: boto3 Converse (default) or the openai SDK on Bedrock's OpenAI-compatible endpoint.
    gpt_oss_transport: Literal["converse", "openai"] = "converse"
    llm_timeout_seconds: float = 120.0
    # What the chat UI shows under a data answer (new replies and history). Both are still saved for the audit.
    # true (default): gold tables are used, gold first. false: every query is written on silver tables only; gold tables
    # are never searched, described or queried.
    gold_required: bool = True
    # Knowledge content (see KNOWLEDGE_STANDARD.md). Empty = knowledge_base/ in the working folder.
    knowledge_dir: str = ""

    # Use the pack's knowledge_base/examples.yaml (verified question -> SQL pairs) as few-shot examples for the SQL writers. Off by default:
    # the examples hold one client's data values (accounts, entities, periods), which mislead on another client's data.
    sql_examples_enabled: bool = False

    # Databricks (service principal only)
    databricks_server_hostname: str | None = None
    databricks_http_path: str | None = None
    databricks_catalog: str = "main"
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
    mcp_poll_interval_seconds: float = 1.0
    column_values_cache_seconds: float = 21600.0  # 6 h; stored values and period lists change rarely

    # Agent budgets
    agent_max_steps: int = 15
    agent_max_seconds: float = 300.0
    # Size of one model request, in estimated tokens (0 = no limit). Above the first, old lookup results and long error
    # texts are removed from the conversation; a request still above the second is not sent.
    request_trim_tokens: int = 70_000
    request_max_tokens: int = 120_000
    # The same limits worked out from what a model can take, in tokens (0 = not known, only the two limits above count). One number
    # for every model, or one for each (JSON, any part of the model name: {"gpt-oss": 128000}). What is left for a request is the
    # limit minus room for the reply: RESPONSE_TOKEN_RESERVE, or what the call asks for when that is more. Above the warning share
    # of it the request is trimmed and logged, above the critical share it is not sent.
    model_context_limit: int = Field(default=0, ge=0)
    model_context_limits: dict[str, PositiveInt] = Field(default_factory=dict)
    response_token_reserve: int = Field(default=0, ge=0)
    context_warning_threshold: float = Field(default=0.8, gt=0, le=1)
    context_critical_threshold: float = Field(default=0.95, gt=0, le=1)
    # Trim the requests of one agent earlier than REQUEST_TRIM_TOKENS (JSON: {"sql_agent": 40000}).
    agent_input_budgets: dict[str, PositiveInt] = Field(default_factory=dict)
    # When a request is trimmed, also remove an earlier query result if the same query was run again later.
    supersede_by_signature_enabled: bool = False
    # What one query result or list of stored values adds to a request, in characters. A larger one is cut at whole rows, and says so.
    data_result_chars: int = Field(default=20_000, ge=1000, le=20_000)
    # Model calls for one question, all agents together (0 = no limit). At the limit each running agent writes down what it has.
    agent_max_llm_calls: int = Field(default=0, ge=0)
    agent_max_sql_calls: int = 10
    sql_row_limit: int = 1000
    sql_rows_to_model: int = 50
    # Checks before a query is sent, one switch each. A refusal names what is wrong, so the agent can correct the query.
    # A column that is not on its table's page is refused, with the closest names.
    sql_check_columns: bool = False
    # A table of a business area the question is not about is refused once; the same query sent again runs.
    sql_routed_tables: bool = False
    # The rules about single tables in source_rules.yaml of the knowledge base: a table that holds only some entities is refused when
    # the query names none, and the usual filter of a table is added when the query leaves it out (tools/source_rules.py).
    sql_source_rules: bool = False
    # After this many refused, failed or empty queries for one question no more are run (0 = no limit).
    sql_problem_cap: int = Field(default=0, ge=0)

    # Values read from the database are given to the models inside a marked block, with a note when a value reads like an
    # instruction (runtime/envelope.py).
    untrusted_data_envelope_enabled: bool = False
    # The question comes after its background (history, definitions, tables) instead of before it.
    question_last_enabled: bool = False
    # Finding the right tables, columns and values, one switch each.
    # Test mode: only tables of these layers (comma separated, e.g. "silver") are used at all. Empty = every layer.
    sql_allowed_layers: str = ""
    # Show only the examples whose business words match the question at least this much (0 to 1). When some match
    # as much as the second number, only those. Off: always the 3 nearest. Needs SQL_EXAMPLES_ENABLED.
    examples_by_relevance: bool = False
    example_min_match: float = Field(default=0.4, ge=0, le=1)
    example_close_match: float = Field(default=0.8, ge=0, le=1)
    # Tables with at least this many columns are shown with the details of the columns that matter, the others by name only.
    prune_columns_enabled: bool = False
    prune_min_columns: int = Field(default=100, ge=1)
    # The index of stored values (knowledge/values.py): a file built by a scheduled job (tools/build_values.py). It holds data:
    # keep it out of Git. The first switch refuses, once, a filter on a value the column does not hold; the second tells the
    # SQL writer which words of the question are stored values.
    sql_check_values: bool = False
    resolve_values_enabled: bool = False
    value_index_file: str = ""
    value_index_max_values: int = Field(default=500, ge=1)  # columns with more different values are left out
    value_index_reload_minutes: float = Field(default=60.0, ge=0)  # how often the app looks for a newer file

    # Access file. Empty = rbac.yaml of the pack (relative paths resolve against the package directory)
    rbac_file: str = ""

    def aws_credentials(self) -> "AwsCredentials | None":
        """Explicit keys if both are set, else None (the SDKs then use the profile, the role or exported env keys)."""
        if self.aws_access_key_id and self.aws_secret_access_key:
            token = self.aws_session_token.get_secret_value() if self.aws_session_token else None
            return AwsCredentials(self.aws_access_key_id.get_secret_value(), self.aws_secret_access_key.get_secret_value(), token)
        return None

    @field_validator("react_engine")
    @classmethod
    def check_react_engine(cls, value: str) -> str:
        """A misspelt engine stops the app at start-up."""
        if value in ENGINE_MODULES or (value.isidentifier() and importlib.util.find_spec(engine_module(value))):
            return value
        raise ValueError(f"REACT_ENGINE must be one of {', '.join(ENGINE_MODULES)}, or an installed text2sql_engine_<name>")

    @model_validator(mode="after")
    def check_context_thresholds(self) -> "KitSettings":
        if self.context_warning_threshold > self.context_critical_threshold:
            raise ValueError("CONTEXT_WARNING_THRESHOLD must not be above CONTEXT_CRITICAL_THRESHOLD")
        return self

    @model_validator(mode="after")
    def check_value_index(self) -> "KitSettings":
        if (self.sql_check_values or self.resolve_values_enabled) and not self.value_index_file:
            raise ValueError("SQL_CHECK_VALUES and RESOLVE_VALUES_ENABLED need VALUE_INDEX_FILE")
        return self

    @property
    def value_index_path(self) -> Path | None:
        return Path(self.value_index_file).resolve() if self.value_index_file else None

    def engine_options(self) -> dict[str, Any]:
        """RunContext.extras for the engines and agents: which engine runs, its options, and how text is put to the model."""
        return {n: getattr(self, n) for n in type(self).model_fields if n in RUN_OPTIONS or n.startswith("claude_agent_sdk_")}

    @property
    def knowledge_path(self) -> Path:
        return Path(self.knowledge_dir or "knowledge_base").resolve()

    @property
    def rbac_path(self) -> Path:
        """The access file: role -> business areas. Default: rbac.yaml next to the knowledge folder."""
        return Path(self.rbac_file).resolve() if self.rbac_file else self.knowledge_path.parent / "rbac.yaml"


class Layers(BaseModel):
    """The table layers of this industry's Databricks. A layer's name is also the name of its schema."""

    model_config = ConfigDict(extra="forbid", str_min_length=1)

    detail: str  # cleaned source data; always there
    business: str | None = None  # ready-made business tables, preferred when they fit; none = only detail tables
    others: list[str] = Field(default_factory=list)  # may have pages, get no preference

    @model_validator(mode="after")
    def _check(self) -> "Layers":
        if len(set(self.names)) != len(self.names) or not all(re.fullmatch(r"[a-z]\w*", n) for n in self.names):
            raise ValueError("layers must be different lower-case schema names")
        return self

    @property
    def names(self) -> list[str]:
        return [n for n in (*self.others, self.detail, self.business) if n]


class Entity(BaseModel):
    """What the data is split by, e.g. company or hospital. A question that names none is asked about, when `ask`."""

    model_config = ConfigDict(extra="forbid", str_min_length=1)

    one: str
    many: str
    ask: bool = True


class DataProfile(BaseModel):
    """What the kit must know about a project's data besides the knowledge files."""

    layers: Layers = Field(default_factory=lambda: Layers(detail="silver", business="gold", others=["bronze"]))
    entity: Entity = Field(default_factory=lambda: Entity(one="company", many="companies"))


_settings: Callable[[], KitSettings] | None = None
_profile: Callable[[], Any] | None = None


def use_settings(settings: KitSettings | Callable[[], KitSettings], profile: Any = None) -> None:
    """Give the kit the project's settings and data profile (or functions that return them, called when first needed)."""
    global _settings, _profile
    if "text2sql_kit.knowledge.loader" in sys.modules:  # it has read them already
        raise RuntimeError("call use_settings once, before importing the rest of text2sql_kit (one project per process)")
    _settings = settings if callable(settings) else lambda: settings
    if profile is not None:
        _profile = profile if callable(profile) else lambda: profile


@lru_cache(maxsize=1)
def _default_settings() -> KitSettings:
    return KitSettings()


@lru_cache(maxsize=1)
def _default_profile() -> DataProfile:
    return DataProfile()


def get_settings() -> KitSettings:
    return _settings() if _settings else _default_settings()


def get_profile() -> Any:
    """`.layers` and `.entity` of the project."""
    return _profile() if _profile else _default_profile()


# Different Databricks instances use different catalog names; the table names are the same in every catalog. Knowledge pages and
# prompts are written with CATALOG_TOKEN in place of the catalog name and it is filled in whenever they are loaded.
CATALOG_TOKEN = "__CATALOG__"


def with_catalog(text: str, catalog: str | None = None) -> str:
    """Text written with CATALOG_TOKEN, with the configured catalog (or the one given) in its place."""
    return text.replace(CATALOG_TOKEN, catalog or get_settings().databricks_catalog)
