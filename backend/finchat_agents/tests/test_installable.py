"""finchat as an installed package: what goes in, what must stay out, and where the app's own files are."""
from __future__ import annotations

import os
import subprocess
import sys
import tomllib
import zipfile
from pathlib import Path

import pytest

import finchat_agents
from finchat_agents import config as cfg

ROOT = cfg.PACKAGE_DIR
PROJECT = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))


def test_every_code_folder_is_in_the_package():
    skip = {"tests", "docs", "reference"}
    found = {".".join(["finchat_agents", *p.parent.relative_to(ROOT).parts]) for p in ROOT.rglob("__init__.py")
             if not skip & set(p.relative_to(ROOT).parts)}
    assert found == set(PROJECT["tool"]["setuptools"]["packages"])
    assert PROJECT["project"]["version"] == finchat_agents.__version__


def test_the_versions_of_kit_and_pack_agree_with_their_packages():
    import text2sql_kit

    from finchat_agents.pack import get_pack

    versions = {ROOT.parent / "text2sql_kit": text2sql_kit.__version__, cfg.get_settings().pack_path: get_pack().version}
    for folder, version in versions.items():
        file = folder / "pyproject.toml"  # not there when it is installed, or on an industry branch
        assert not file.is_file() or tomllib.loads(file.read_text(encoding="utf-8"))["project"]["version"] == version


def test_the_package_holds_its_files_and_nothing_of_the_company(tmp_path):
    """Builds the real wheel from a copy that also holds files which must never be shipped."""
    import shutil

    pytest.importorskip("setuptools")
    src = tmp_path / "finchat_agents"
    shutil.copytree(ROOT, src, ignore=shutil.ignore_patterns("tests", "docs", "reference", "__pycache__", "eval_reports", "guardrails_local", ".*"))
    for name in (".env", "guardrails/guardrail.yaml", "guardrails/packs/core/10_rule.md", "guardrails_local/x.md", "eval_reports/details_1.csv",
                 "config/environments/prod.yaml", "outputs/a.xlsx", "traces/events.jsonl", "industries/health/questions.yaml"):
        (src / name).parent.mkdir(parents=True, exist_ok=True)
        (src / name).write_text("COMPANY-SECRET", encoding="utf-8")
    for name in ("pack.yaml", "knowledge_base/tables/silver.t.md"):
        (src / "industries/health" / name).parent.mkdir(parents=True, exist_ok=True)
        (src / "industries/health" / name).write_text("x", encoding="utf-8")
    code = "import os, sys; from setuptools import build_meta as b; os.chdir(sys.argv[1]); print(b.build_wheel(sys.argv[2]))"
    run = subprocess.run([sys.executable, "-c", code, str(src), str(tmp_path)], capture_output=True, text=True, timeout=120)
    assert run.returncode == 0, run.stderr[-800:]
    with zipfile.ZipFile(next(tmp_path.glob("*.whl"))) as wheel:
        names = set(wheel.namelist())
        assert not [n for n in names if b"COMPANY-SECRET" in wheel.read(n)]
    for wanted in ("config.py", "agents/prompts/supervisor.md", "guardrails/overrides/50_grounded_answering.md", "storage/aiops_ddl.sql",
                   "storage/eval_ddl.sql", "api/app.py", "industries/health/pack.yaml",
                   "industries/health/knowledge_base/tables/silver.t.md"):
        assert f"finchat_agents/{wanted}" in names, wanted


def test_where_the_apps_own_files_are(tmp_path, monkeypatch):
    monkeypatch.delenv("FINCHAT_HOME", raising=False)
    installed = Path(os.sep) / "app" / "venv" / "site-packages" / "finchat_agents"
    monkeypatch.chdir(tmp_path)
    assert cfg.app_folder(installed) == Path.cwd() and cfg.app_folder(ROOT) is None  # from the repository nothing changes
    monkeypatch.setenv("FINCHAT_HOME", str(tmp_path / "home"))
    assert cfg.app_folder(installed) == cfg.app_folder(ROOT) == (tmp_path / "home").resolve()
