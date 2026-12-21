"""Pipeline check: an industry branch changes only its own folder, and main holds no industry content.

    python ci/check_branch.py --target industry/insurance      # a pull request into, or a build of, industry/insurance
    python ci/check_branch.py --target main                    # a pull request into main

--target: the branch the change is for (default: from the pipeline's variables). The changes are those of HEAD since it last took over
--base (default origin/main). Exit code 1 stops the pipeline.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_tools import FOLDER, PREFIX, GitError, changed_files, git, industry_of, not_allowed  # noqa: E402


def default_target() -> str:
    return (os.environ.get("SYSTEM_PULLREQUEST_TARGETBRANCH") or os.environ.get("BUILD_SOURCEBRANCH")
            or git("rev-parse", "--abbrev-ref", "HEAD").stdout.strip())


def check(target: str, base: str = "origin/main", root: str = "", cwd: Path | str = ".") -> list[str]:
    """Problems, empty when all is well."""
    industry = industry_of(target)
    if target.replace("refs/heads/", "").startswith(PREFIX) and not industry:
        return [f"branch name '{target}': use {PREFIX}<name> with lower-case letters, digits and _"]
    if git("merge-base", base, "HEAD", cwd=cwd, ok=(0, 1)).returncode:
        return [f"no common history with {base}. In the pipeline set fetchDepth: 0"]
    bad = not_allowed(changed_files(base, cwd=cwd), industry, root)
    if not bad:
        return []
    shown = [f"  {f}" for f in bad[:20]] + ([f"  ... and {len(bad) - 20} more"] if len(bad) > 20 else [])
    where = f"{FOLDER}/{industry}/" if industry else ""
    return ([f"{PREFIX}{industry} may only change {where}. Move these changes to main; the automatic merge brings them back:", *shown]
            if industry else [f"industry content does not belong on main. Put it on its {PREFIX}<name> branch:", *shown])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--target", default="")
    ap.add_argument("--base", default="origin/main")
    ap.add_argument("--root", default="", help="folder of the chatbot in the repository, when it is not the top")
    args = ap.parse_args()
    try:
        target = args.target or default_target()
        problems = check(target, args.base, args.root)
    except GitError as exc:
        print(f"check could not run: {exc}")
        return 1
    print("\n".join(problems) or f"OK: only allowed files are changed for {target}")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
