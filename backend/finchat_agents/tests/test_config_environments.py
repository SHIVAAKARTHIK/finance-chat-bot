"""APP_ENV picks the YAML files; env vars beat YAML; prod refuses to start with settings missing."""
from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

import finchat_agents.config as cfg

KEYS = ("APP_ENV", "DATABRICKS_CATALOG", "REACT_ENGINE", "AZURE_CLIENT_SECRET", "AZURE_TENANT_ID", "AZURE_CLIENT_ID",
        "DATABRICKS_MCP_URL", "DATABRICKS_AUTH", "DATA_ACCESS", "CLAUDE_PROVIDER", "ANTHROPIC_API_KEY")


@pytest.fixture()
def envdir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    for k in KEYS:
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(cfg, "ENVIRONMENTS_DIR", tmp_path)
    monkeypatch.setattr(cfg, "ENV_FILE", tmp_path / ".env")  # no .env here
    return tmp_path


def make(**kw) -> cfg.Settings:
    return cfg.Settings(_env_file=None, **kw)


def test_default_is_dev_and_reads_base(envdir: Path):
    (envdir / "base.yaml").write_text("databricks_catalog: from_base\nreact_engine: own\n", encoding="utf-8")
    s = make()
    assert s.app_env == "dev" and s.databricks_catalog == "from_base"


def test_instance_file_overrides_base(envdir: Path, monkeypatch):
    (envdir / "base.yaml").write_text("databricks_catalog: from_base\nreact_engine: own\n", encoding="utf-8")
    (envdir / "qa.yaml").write_text("databricks_catalog: from_qa\n", encoding="utf-8")
    monkeypatch.setenv("APP_ENV", "qa")
    s = make()
    assert s.app_env == "qa" and s.databricks_catalog == "from_qa" and s.react_engine == "own"


def test_other_instance_file_is_ignored(envdir: Path, monkeypatch):
    (envdir / "prod.yaml").write_text("databricks_catalog: from_prod\n", encoding="utf-8")
    monkeypatch.setenv("APP_ENV", "demo")
    assert make().databricks_catalog != "from_prod"


def test_env_var_beats_yaml(envdir: Path, monkeypatch):
    (envdir / "dev.yaml").write_text("databricks_catalog: from_yaml\n", encoding="utf-8")
    monkeypatch.setenv("DATABRICKS_CATALOG", "from_env")
    assert make().databricks_catalog == "from_env"


def test_unknown_instance_name_is_an_error(envdir: Path, monkeypatch):
    monkeypatch.setenv("APP_ENV", "staging")
    with pytest.raises(ValueError, match="APP_ENV"):
        make()


def test_missing_files_are_fine(envdir: Path):
    assert make().app_env == "dev"


PROD_YAML = "azure_tenant_id: t\nazure_client_id: c\ndatabricks_mcp_url: https://x\n"


def test_prod_needs_its_settings(envdir: Path, monkeypatch):
    monkeypatch.setenv("APP_ENV", "prod")
    with pytest.raises(ValidationError) as e:
        make()
    text = str(e.value)
    assert "DATABRICKS_MCP_URL" in text and "AZURE_CLIENT_SECRET" in text


def test_prod_starts_when_complete(envdir: Path, monkeypatch):
    (envdir / "prod.yaml").write_text(PROD_YAML, encoding="utf-8")
    monkeypatch.setenv("APP_ENV", "prod")
    monkeypatch.setenv("AZURE_CLIENT_SECRET", "from-key-vault")
    assert make().app_env == "prod"


def test_dev_does_not_need_them(envdir: Path):
    assert make().app_env == "dev"


def test_prod_error_never_shows_secret_value(envdir: Path, monkeypatch):
    monkeypatch.setenv("APP_ENV", "prod")
    monkeypatch.setenv("AZURE_CLIENT_SECRET", "super-secret-value")
    with pytest.raises(ValidationError) as e:
        make()
    assert "super-secret-value" not in str(e.value)


def test_example_files_load():
    """Every committed example parses and only uses setting names that exist."""
    import yaml

    folder = Path(cfg.__file__).parent / "config" / "environments"
    fields = set(cfg.Settings.model_fields)
    for f in folder.glob("*.example.yaml"):
        data = yaml.safe_load(f.read_text(encoding="utf-8"))
        assert set(data) <= fields, (f.name, set(data) - fields)
