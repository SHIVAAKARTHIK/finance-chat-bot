"""Bring main into every industry branch.

    python ci/sync_branches.py                                       # try it: merges and tests, pushes nothing
    python ci/sync_branches.py --push --test "python ci/run_tests.py"   # what the pipeline runs

For each branch industry/<name>, in a temporary working copy: merge origin/main, check that only its own folder differs from main, run
the tests, push. A branch with a conflict, a forbidden change or a failing test is left exactly as it was and reported; the others
go on. Never forces a push. Exit code 1 when a branch needs a person.
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_branch import check  # noqa: E402
from git_tools import PREFIX, GitError, git, industry_of  # noqa: E402


@dataclass
class Outcome:
    branch: str
    state: str  # up to date | merged | pushed | needs a person
    note: str = ""


def industry_branches(repo: Path, remote: str) -> list[str]:
    out = git("for-each-ref", "--format=%(refname:strip=3)", f"refs/remotes/{remote}/{PREFIX}", cwd=repo).stdout
    return sorted(b for b in out.split() if industry_of(b))


def sync_one(repo: Path, branch: str, *, remote: str, main: str, test: str, push: bool, root: str) -> Outcome:
    base, tip = f"{remote}/{main}", f"{remote}/{branch}"
    if git("merge-base", "--is-ancestor", base, tip, cwd=repo, ok=(0, 1)).returncode == 0:
        return Outcome(branch, "up to date")
    folder = Path(tempfile.mkdtemp(prefix="sync_"))
    copy = folder / "finchat_agents"  # the name of the Python package, for the tests
    try:
        git("worktree", "add", "--quiet", "--detach", str(copy), tip, cwd=repo)
        merge = git("merge", "--no-ff", "-m", f"Merge {main} into {branch}", base, cwd=copy, ok=(0, 1, 2, 128))
        if merge.returncode:
            files = git("diff", "--name-only", "--diff-filter=U", cwd=copy).stdout.split("\n")
            reason = ", ".join(f for f in files if f) or (merge.stderr or merge.stdout).strip()[-300:]
            return Outcome(branch, "needs a person", f"merge conflict: {reason}")
        if problems := check(branch, base, root, cwd=copy):
            return Outcome(branch, "needs a person", " ".join(p.strip() for p in problems))
        if test:
            env = {**os.environ, "INDUSTRY": industry_of(branch) or ""}
            run = subprocess.run(test, shell=True, cwd=copy, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
            if run.returncode:
                return Outcome(branch, "needs a person", "tests failed: " + " | ".join((run.stdout + run.stderr).strip().splitlines()[-8:]))
        if not push:
            return Outcome(branch, "merged", "not pushed (add --push)")
        pushed = git("push", remote, f"HEAD:refs/heads/{branch}", cwd=copy, ok=(0, 1, 128))  # refused if the branch moved meanwhile
        if pushed.returncode:
            return Outcome(branch, "needs a person", "push refused: " + pushed.stderr.strip()[-300:])
        return Outcome(branch, "pushed")
    except GitError as exc:
        return Outcome(branch, "needs a person", str(exc))
    finally:
        git("worktree", "remove", "--force", str(copy), cwd=repo, ok=(0, 1, 128))
        shutil.rmtree(folder, ignore_errors=True)
        git("worktree", "prune", cwd=repo)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--push", action="store_true")
    ap.add_argument("--test", default="", help="command run in every merged working copy, with INDUSTRY set")
    ap.add_argument("--only", nargs="*", default=[], help="industries, e.g. insurance")
    ap.add_argument("--remote", default="origin")
    ap.add_argument("--main", default="main")
    ap.add_argument("--root", default="", help="folder of the chatbot in the repository, when it is not the top")
    args = ap.parse_args()
    repo = Path(git("rev-parse", "--show-toplevel").stdout.strip())
    git("fetch", "--quiet", "--prune", args.remote, cwd=repo)
    branches = [b for b in industry_branches(repo, args.remote) if not args.only or industry_of(b) in args.only]
    if not branches:
        print(f"no {PREFIX}* branches on {args.remote}")
        return 0
    results = [sync_one(repo, b, remote=args.remote, main=args.main, test=args.test, push=args.push, root=args.root) for b in branches]
    for r in results:
        print(f"{r.branch}: {r.state}{' - ' + r.note if r.note else ''}")
    waiting = [r.branch for r in results if r.state == "needs a person"]
    if waiting:
        print(f"\n{len(waiting)} of {len(results)} branches were NOT updated: {', '.join(waiting)}")
    return 1 if waiting else 0


if __name__ == "__main__":
    raise SystemExit(main())
