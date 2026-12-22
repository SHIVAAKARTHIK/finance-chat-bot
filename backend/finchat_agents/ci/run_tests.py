"""The tests of one branch, for the pipelines: the content of its industry, then the tests of the code.

The code's tests use the insurance content. Its wording is lent to them from industry/insurance on every other branch, for the time of
the run. The knowledge base is another repository: check it out as finchat_knowledge, next to finchat_agents.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LENT = "insurance"


def run(*cmd: str, industry: str) -> None:
    print("+", " ".join(cmd[1:]), f"(INDUSTRY={industry})", flush=True)
    if subprocess.run(cmd, cwd=ROOT, env={**os.environ, "INDUSTRY": industry, "PYTHONPATH": str(ROOT.parent)}).returncode:
        raise SystemExit(1)


def main() -> None:
    if ROOT.name != "finchat_agents":  # the folder is the Python package, so its name matters
        raise SystemExit(f"check the repository out into a folder named finchat_agents (it is {ROOT.name})")
    industry = os.environ.get("INDUSTRY") or LENT
    for name in {industry, LENT}:
        if not (ROOT.parent / "finchat_knowledge" / name).is_dir():
            raise SystemExit(f"no knowledge base for {name}: check the finchat-knowledge repository out next to finchat_agents, as finchat_knowledge")
    own = ROOT / "industries" / industry
    if (own / "pack.yaml").is_file():
        run(sys.executable, "-m", "finchat_agents.knowledge.loader", industry=industry)  # wording, pages, joins and access file are valid
    lent = ROOT / "industries" / LENT
    borrow = not (lent / "pack.yaml").is_file()
    if borrow:
        ref = f"refs/remotes/origin/industry/{LENT}"
        if subprocess.run(["git", "rev-parse", "--quiet", "--verify", ref], cwd=ROOT, capture_output=True).returncode:
            subprocess.run(["git", "fetch", "--quiet", "origin", f"+refs/heads/industry/{LENT}:{ref}"], cwd=ROOT, check=True)
        archive = subprocess.run(["git", "archive", "--format=tar", ref, f"industries/{LENT}"], cwd=ROOT, check=True, capture_output=True)
        subprocess.run([sys.executable, "-c", "import sys, tarfile; tarfile.open(fileobj=sys.stdin.buffer, mode='r|').extractall('.', filter='data')"],
                       cwd=ROOT, input=archive.stdout, check=True)
    try:
        run(sys.executable, "-m", "pytest", "-q", "tests", industry=LENT)
    finally:
        if borrow:
            shutil.rmtree(lent, ignore_errors=True)


if __name__ == "__main__":
    main()
