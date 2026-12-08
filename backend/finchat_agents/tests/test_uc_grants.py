"""The grant-SQL printer reads tables, domains and groups from files only; it never runs SQL."""
from __future__ import annotations

import pytest
import yaml

from finchat_agents.access.rbac import AccessConfig
from finchat_agents.deploy import uc_grants
from finchat_agents.knowledge.loader import Knowledge

ACCESS = {
    "domains": {"aa": "Area A", "bb": "Area B"},
    "roles": {"all_roles": {"domains": ["*"]}, "a_reader": {"domains": ["aa"]}, "b_reader": {"domains": ["bb"]}},
}
COLUMNS = "\n## Columns\n\n| Column | Type | Meaning | Also called | SQL expression |\n|---|---|---|---|---|\n| `A` | string | a |  | `A` |\n"


def _page(root, schema, name, domain, extra=""):
    (root / "tables").mkdir(exist_ok=True)
    (root / "tables" / f"{schema}.{name}.md").write_text(
        f"---\nname: {name}\nschema: {schema}\ncatalog: cat_x\nlayer: {schema}\ndomain: {domain}\npurpose: p\ngrain: g\n{extra}---\n# {name}\n{COLUMNS}",
        encoding="utf-8",
    )


@pytest.fixture
def env(tmp_path):
    _page(tmp_path, "silver", "t_a", "aa")
    _page(tmp_path, "gold", "t_b", "bb")
    _page(tmp_path, "gold", "t_none", "null")
    _page(tmp_path, "gold", "t_broken", "aa", "status: broken\n")
    _page(tmp_path, "gold", "t_old", "aa", "superseded_by: [gold.t_b]\n")
    rbac = tmp_path / "rbac.yaml"
    rbac.write_text(yaml.safe_dump(ACCESS), encoding="utf-8")
    kb = Knowledge.load(tmp_path, rbac_file=rbac, strict=False)
    return kb.tables, AccessConfig(ACCESS), tmp_path, rbac


def test_group_gets_only_its_domain_tables(env):
    pages, access, *_ = env
    sql = "\n".join(uc_grants.build_grants(pages, access, {"Group One": "a_reader"}))
    assert "GRANT USE CATALOG ON CATALOG `cat_x` TO `Group One`;" in sql
    assert "GRANT USE SCHEMA ON SCHEMA `cat_x`.`silver` TO `Group One`;" in sql
    assert "GRANT SELECT ON TABLE `cat_x`.`silver`.`t_a` TO `Group One`;" in sql
    assert "`t_b`" not in sql.split("-- Skipped")[0]
    assert "GRANT USE SCHEMA ON SCHEMA `cat_x`.`gold`" not in sql


def test_star_role_gets_every_table_that_has_a_domain(env):
    pages, access, *_ = env
    sql = "\n".join(uc_grants.build_grants(pages, access, {"G": "all_roles"}))
    assert sql.count("GRANT SELECT ON TABLE") == 2  # t_a and t_b only


def test_skipped_tables_are_listed_not_granted(env):
    pages, access, *_ = env
    sql = "\n".join(uc_grants.build_grants(pages, access, {"G": "all_roles"}))
    grants = [ln for ln in sql.splitlines() if ln.startswith("GRANT")]
    assert not any(name in ln for ln in grants for name in ("t_none", "t_broken", "t_old"))
    assert "Skipped (no domain)" in sql and "Skipped (broken)" in sql and "Skipped (replaced by another table)" in sql


def test_only_select_is_ever_granted(env):
    pages, access, *_ = env
    lines = uc_grants.build_grants(pages, access, {"G": "all_roles", "H": "b_reader"})
    for ln in (ln for ln in lines if not ln.startswith("--") and ln):
        assert ln.startswith(("GRANT USE CATALOG", "GRANT USE SCHEMA", "GRANT SELECT ON TABLE"))
    assert not any(w in "\n".join(lines).upper() for w in ("MODIFY", "ALL PRIVILEGES", "REVOKE", "DROP", "INSERT"))


def test_unknown_role_is_an_error(env):
    pages, access, *_ = env
    with pytest.raises(uc_grants.GrantInputError, match="nope"):
        uc_grants.build_grants(pages, access, {"G": "nope"})


def test_backtick_in_group_name_is_escaped():
    assert uc_grants.quote("a`b c") == "`a``b c`"


def test_main_prints_sql_and_reports_bad_input(env, tmp_path, capsys):
    _, _, root, rbac = env
    groups = tmp_path / "groups.yaml"
    groups.write_text(yaml.safe_dump({"groups": {"Group One": "a_reader"}}), encoding="utf-8")
    assert uc_grants.main(["--groups-file", str(groups), "--rbac-file", str(rbac), "--knowledge-dir", str(root)]) == 0
    assert "GRANT SELECT ON TABLE `cat_x`.`silver`.`t_a` TO `Group One`;" in capsys.readouterr().out
    groups.write_text("groups: {}\n", encoding="utf-8")
    assert uc_grants.main(["--groups-file", str(groups), "--rbac-file", str(rbac), "--knowledge-dir", str(root)]) == 2
