"""Small git helpers for the branch scripts. Only the standard library, so the scripts run in any pipeline."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

PREFIX = "industry/"  # industry branches: industry/insurance, industry/health, ...
FOLDER = "industries"  # their content: industries/<name>/
NAME = re.compile(r"[a-z][a-z0-9_]*")


class GitError(RuntimeError):
    pass


def git(*args: str, cwd: Path | str = ".", ok: tuple[int, ...] = (0,)) -> subprocess.CompletedProcess[str]:
    run = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if run.returncode not in ok:
        raise GitError(f"git {' '.join(args)} failed: {(run.stderr or run.stdout).strip()[-600:]}")
    return run


def industry_of(branch: str) -> str | None:
    """The industry of a branch name (refs/heads/ and origin/ are ignored), or None for any other branch."""
    short = re.sub(r"^(refs/heads/|refs/remotes/)?(origin/)?", "", branch)
    name = short.removeprefix(PREFIX) if short.startswith(PREFIX) else ""
    return name if NAME.fullmatch(name) else None


def changed_files(base: str, head: str = "HEAD", cwd: Path | str = ".") -> list[str]:
    """Files that differ between `head` and the point where it last took over `base`. A renamed file counts at both places."""
    out = git("-c", "core.quotepath=off", "diff", "--name-only", "--no-renames", "-z", f"{base}...{head}", cwd=cwd).stdout
    return [f for f in out.split("\0") if f]


def not_allowed(files: list[str], industry: str | None, root: str = "") -> list[str]:
    """The files a branch may not change: for an industry branch all outside its folder, for others all industry content.
    `root`: the folder of the chatbot in the repository, when it is not the top."""
    base = f"{root.strip('/')}/" if root.strip("/") else ""
    if industry:
        return [f for f in files if not f.startswith(f"{base}{FOLDER}/{industry}/")]
    return [f for f in files if f.startswith(f"{base}{FOLDER}/") and f != f"{base}{FOLDER}/README.md"]
