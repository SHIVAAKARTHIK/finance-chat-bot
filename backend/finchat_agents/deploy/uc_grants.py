"""Print Unity Catalog GRANT statements for the finance role groups. It only prints SQL; it never connects or runs anything.

    python -m finchat_agents.deploy.uc_grants --groups-file config/uc_groups.yaml > grants.sql

Inputs (nothing is hardcoded here):
  * table pages in the knowledge base, `tables/` (catalog, schema, name, domain, status)
  * the access file (`--rbac-file`, default `rbac.yaml` of the industry pack): role -> domains
  * the group file (`--groups-file`): Databricks group name -> role name. It holds company group names, so keep the
    real file out of the public repo (see `config/uc_groups.example.yaml`).

A group gets USE CATALOG, USE SCHEMA and SELECT on every active table whose domain its role allows. Tables with no
domain, tables marked broken and tables replaced by another table are skipped and listed in comments. Review the
output, then run it yourself in a Databricks SQL editor as a catalog or schema owner.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

from text2sql_kit.access.rbac import AccessConfig
from ..config import get_settings
from text2sql_kit.knowledge.loader import KNOWLEDGE_DIR, Knowledge
from text2sql_kit.knowledge.models import TablePage


class GrantInputError(ValueError):
    pass


def quote(identifier: str) -> str:
    """Backtick-quote one SQL identifier (group names may contain spaces)."""
    return "`" + identifier.replace("`", "``") + "`"


def load_group_roles(path: Path) -> dict[str, str]:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    groups = data.get("groups")
    if not isinstance(groups, dict) or not groups:
        raise GrantInputError(f"{path}: expected a 'groups:' mapping of group name -> role name")
    return {str(g): str(r) for g, r in groups.items()}


def tables_for_role(pages: dict[str, TablePage], domains: list[str]) -> list[TablePage]:
    allow_all = "*" in domains
    return sorted(
        (p for p in pages.values()
         if p.meta.status == "active" and p.meta.domain and not p.meta.superseded_by
         and (allow_all or p.meta.domain in domains)),
        key=lambda p: p.meta.fqn,
    )


def skipped_tables(pages: dict[str, TablePage]) -> dict[str, list[str]]:
    reasons: dict[str, list[str]] = {"no domain": [], "broken": [], "replaced by another table": []}
    for p in pages.values():
        if p.meta.status != "active":
            reasons["broken"].append(p.meta.fqn)
        elif p.meta.superseded_by:
            reasons["replaced by another table"].append(p.meta.fqn)
        elif not p.meta.domain:
            reasons["no domain"].append(p.meta.fqn)
    return {k: sorted(v) for k, v in reasons.items() if v}


def build_grants(pages: dict[str, TablePage], access: AccessConfig, group_roles: dict[str, str]) -> list[str]:
    """Return the SQL file as lines."""
    unknown = sorted({r for r in group_roles.values() if r not in access.roles})
    if unknown:
        raise GrantInputError(f"roles not in the access file: {', '.join(unknown)}")

    lines = [
        "-- Unity Catalog grants for the finance role groups. Generated text: review it, then run it yourself.",
        "-- Only SELECT is granted. Nothing here changes the service principal's own grants.",
        "",
    ]
    for group, role_name in group_roles.items():
        role = access.roles[role_name]
        tables = tables_for_role(pages, role.domains)
        lines.append(f"-- Group {group}: role {role_name}, domains {', '.join(role.domains) or '(none)'}, {len(tables)} tables")
        if not tables:
            lines += ["-- no tables match this role; nothing to grant", ""]
            continue
        g = quote(group)
        for catalog in sorted({t.meta.catalog for t in tables}):
            lines.append(f"GRANT USE CATALOG ON CATALOG {quote(catalog)} TO {g};")
        for catalog, schema in sorted({(t.meta.catalog, t.meta.schema_) for t in tables}):
            lines.append(f"GRANT USE SCHEMA ON SCHEMA {quote(catalog)}.{quote(schema)} TO {g};")
        for t in tables:
            m = t.meta
            lines.append(f"GRANT SELECT ON TABLE {quote(m.catalog)}.{quote(m.schema_)}.{quote(m.name)} TO {g};")
        lines.append("")

    empty = sorted(d for d in access.domains if not any(p.meta.domain == d and p.meta.status == "active" for p in pages.values()))
    for reason, names in skipped_tables(pages).items():
        lines.append(f"-- Skipped ({reason}): {len(names)} tables")
        lines += [f"--   {n}" for n in names]
    if empty:
        lines.append(f"-- Domains with no active table page: {', '.join(empty)}")
    lines += ["", "-- Check one group afterwards, for example:",
              "--   SHOW GRANTS <group in backticks> ON SCHEMA <catalog>.<schema>;"]
    return lines


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--groups-file", type=Path, required=True, help="YAML: groups: {<databricks group>: <role>}")
    ap.add_argument("--rbac-file", type=Path, default=get_settings().rbac_path)
    ap.add_argument("--knowledge-dir", type=Path, default=KNOWLEDGE_DIR)
    args = ap.parse_args(argv)
    try:
        access = AccessConfig(yaml.safe_load(args.rbac_file.read_text(encoding="utf-8")) or {})
        kb = Knowledge.load(args.knowledge_dir, rbac_file=args.rbac_file, strict=False,
                            catalog=get_settings().databricks_catalog)
        lines = build_grants(kb.tables, access, load_group_roles(args.groups_file))
    except (GrantInputError, OSError, ValueError, yaml.YAMLError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
