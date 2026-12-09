"""Settings for finchat_agents, read from environment variables (and backend/.env if present).

Names follow config/.env.example. Secrets are only ever read from the environment; never log Settings.
"""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from typing import Literal, NamedTuple

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PACKAGE_DIR = Path(__file__).resolve().parent
BACKEND_DIR = PACKAGE_DIR.parent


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
    # Who runs the ReAct loop of the Claude agents: our own loop (default) or the Anthropic SDK tool runner. The SDK engine
    # needs a Claude provider (bedrock or anthropic_api); other models always use our loop.
    react_engine: Literal["own", "anthropic_sdk"] = "own"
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

    # Databricks (service principal only)
    databricks_server_hostname: str | None = None
    databricks_http_path: str | None = None
    databricks_catalog: str = "lakehouse_ins_dev"
    # The aiops schema is fixed in code (storage.aiops.ALLOWED_SCHEMA). DATABRICKS_SCHEMA in a shared backend/.env
    # (the backend uses "silver") is deliberately ignored by v3.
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

    # Industries the assistant may answer general-knowledge questions about, comma separated (for example
    # "finance,insurance" or "finance,insurance,logistics"). A general question about anything else is refused. It does not
    # change which company data can be queried.
    allowed_industries: str = "finance"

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

    # Access file (relative paths resolve against the package directory)
    rbac_file: str = "config/rbac.v3.yaml"

    # Tracing
    trace_dir: str = "traces"

    # Files created by actions (export_excel, save_report); one folder per conversation
    output_dir: str = "outputs"

    # Summary agent (task 09): metric definitions for the scheduled cards
    summary_metrics_file: str = "config/summary_metrics.yaml"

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

    @field_validator("allowed_industries")
    @classmethod
    def _industries_are_plain_names(cls, value: str) -> str:
        names = [n.strip() for n in value.split(",") if n.strip()]
        if not names:
            raise ValueError("ALLOWED_INDUSTRIES needs at least one industry, for example: finance,insurance")
        if len(names) > 8 or any(not re.fullmatch(r"[A-Za-z][A-Za-z &/-]{1,40}", n) for n in names):
            raise ValueError("ALLOWED_INDUSTRIES: use up to 8 plain names (letters, spaces, & / -) separated by commas")
        return ",".join(names)

    @property
    def industries(self) -> list[str]:
        return [n for n in self.allowed_industries.split(",") if n]

    @property
    def industries_text(self) -> str:
        """The industries as one phrase for the prompts: "finance", "finance and insurance", "finance, insurance and logistics"."""
        names = self.industries
        return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]

    def resolve_path(self, value: str) -> Path:
        path = Path(value)
        return path if path.is_absolute() else PACKAGE_DIR / path


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


# One catalog for the whole chat: DATABRICKS_CATALOG in backend/.env. Different Databricks instances use different catalog
# names; the table names are the same in every catalog. Knowledge pages, prompts and the summary queries are written with
# LEGACY_CATALOG and are rewritten to the configured name whenever they are loaded (with_catalog).
CATALOG = get_settings().databricks_catalog
LEGACY_CATALOG = "lakehouse_mvpai"


def with_catalog(text: str, catalog: str | None = None) -> str:
    """Text written with the legacy catalog name, with the configured catalog (or the one given) in its place."""
    name = catalog or get_settings().databricks_catalog
    return text if name == LEGACY_CATALOG else text.replace(LEGACY_CATALOG, name)
