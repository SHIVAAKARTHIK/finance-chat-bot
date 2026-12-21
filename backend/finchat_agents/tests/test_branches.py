"""The industry branch scripts (ci/) on real temporary git repositories."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

CI = Path(__file__).resolve().parents[1] / "ci"
sys.path.insert(0, str(CI))
import check_branch  # noqa: E402
import sync_branches  # noqa: E402
from git_tools import industry_of, not_allowed  # noqa: E402

PY = f'"{sys.executable}"'


class Repo:
    def __init__(self, path: Path):
        self.path = path

    def git(self, *args: str) -> str:
        cmd = ["git", "-c", "user.name=t", "-c", "user.email=t@example.org", "-c", "commit.gpgsign=false", *args]
        run = subprocess.run(cmd, cwd=self.path, capture_output=True, text=True)
        assert run.returncode == 0, run.stderr
        return run.stdout.strip()

    def commit(self, files: dict[str, str | None], message: str = "change") -> None:
        for name, text in files.items():
            p = self.path / name
            if text is None:
                p.unlink()
            else:
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(text, encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)

    def on(self, branch: str, files: dict[str, str | None], *, push: bool = True) -> None:
        self.git("checkout", "-q", branch)
        self.commit(files)
        if push:
            self.git("push", "-q", "origin", branch)

    def file(self, branch: str, name: str) -> str:
        self.git("fetch", "-q")
        return self.git("show", f"origin/{branch}:{name}")


@pytest.fixture
def repo(tmp_path, monkeypatch) -> Repo:
    for k, v in {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.org", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.org"}.items():
        monkeypatch.setenv(k, v)
    for k in ("SYSTEM_PULLREQUEST_TARGETBRANCH", "BUILD_SOURCEBRANCH"):
        monkeypatch.delenv(k, raising=False)
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(tmp_path / "server")], check=True)
    subprocess.run(["git", "clone", "-q", str(tmp_path / "server"), str(tmp_path / "work")], check=True, capture_output=True)
    r = Repo(tmp_path / "work")
    r.git("checkout", "-q", "-B", "main")
    r.commit({"agent.py": "v1\n", "prompts/sql.md": "common\n", "industries/README.md": "x\n"})
    r.git("push", "-q", "origin", "main")
    for name in ("insurance", "health"):
        r.git("checkout", "-q", "-b", f"industry/{name}", "main")
        r.on(f"industry/{name}", {f"industries/{name}/pack.yaml": f"name: {name}\n"})
    r.git("fetch", "-q")
    return r


def sync(repo: Repo, monkeypatch, capsys, *args: str) -> tuple[int, str]:
    monkeypatch.chdir(repo.path)
    monkeypatch.setattr(sys, "argv", ["sync", *args])
    code = sync_branches.main()
    assert "sync_" not in repo.git("worktree", "list")  # the temporary copies are gone
    return code, capsys.readouterr().out


# ---- the check

def test_branch_names_and_allowed_files():
    assert industry_of("refs/heads/industry/insurance") == industry_of("origin/industry/insurance") == "insurance"
    assert not any(industry_of(b) for b in ("main", "industry/", "industry/UK health", "feature/industry/x", "industry/a/b"))
    files = ["industries/health/pack.yaml", "industries/healthcare/pack.yaml", "industries/README.md", "agent.py"]
    assert not_allowed(files, "health") == files[1:] and not_allowed(files, None) == files[:2]
    assert not_allowed(["backend/bot/industries/health/a", "industries/health/a"], "health", "backend/bot") == ["industries/health/a"]


def test_its_own_folder_is_fine(repo):
    repo.on("industry/insurance", {"industries/insurance/knowledge_base/rules.md": "rule\n"}, push=False)
    assert check_branch.check("industry/insurance", cwd=repo.path) == []


@pytest.mark.parametrize("files", [
    {"prompts/sql.md": "changed\n"}, {"agent.py": None}, {"industries/health/pack.yaml": "x\n"}, {"new_tool.py": "x\n"}])
def test_anything_else_is_stopped(repo, files):
    repo.on("industry/insurance", files, push=False)
    problems = check_branch.check("industry/insurance", cwd=repo.path)
    assert "may only change industries/insurance/" in problems[0] and next(iter(files)) in problems[1]


def test_moving_a_common_file_into_the_folder_is_stopped(repo):
    repo.git("checkout", "-q", "industry/insurance")
    repo.git("mv", "agent.py", "industries/insurance/agent.py")
    repo.git("commit", "-q", "-m", "move")
    assert "  agent.py" in check_branch.check("industry/insurance", cwd=repo.path)


def test_industry_content_does_not_get_into_main(repo):
    repo.git("checkout", "-q", "-b", "feature", "main")
    repo.git("merge", "-q", "--no-edit", "industry/insurance")
    assert "does not belong on main" in check_branch.check("refs/heads/main", cwd=repo.path)[0]


def test_changes_that_came_from_main_are_not_blamed_on_the_branch(repo):
    repo.on("main", {"agent.py": "v2\n", "tools.py": "new\n"})
    repo.git("fetch", "-q")
    repo.git("checkout", "-q", "industry/insurance")
    assert check_branch.check("industry/insurance", cwd=repo.path) == []  # main is ahead
    repo.git("merge", "-q", "--no-edit", "origin/main")
    assert check_branch.check("industry/insurance", cwd=repo.path) == []  # and after the merge


def test_a_bad_branch_name_is_said(repo):
    assert "use industry/<name>" in check_branch.check("industry/UK-Health", cwd=repo.path)[0]


def test_the_exit_code_stops_the_pipeline(repo, monkeypatch, capsys):
    repo.on("industry/insurance", {"agent.py": "hack\n"}, push=False)
    monkeypatch.chdir(repo.path)
    monkeypatch.setattr(sys, "argv", ["check"])
    monkeypatch.setenv("SYSTEM_PULLREQUEST_TARGETBRANCH", "refs/heads/industry/insurance")  # as Azure Pipelines sets it
    assert check_branch.main() == 1 and "agent.py" in capsys.readouterr().out
    monkeypatch.setattr(sys, "argv", ["check", "--base", "origin/nothing"])
    assert check_branch.main() == 1  # a check that cannot run never lets a change through


# ---- the automatic merge

def test_a_fix_on_main_reaches_every_industry(repo, monkeypatch, capsys):
    repo.on("main", {"agent.py": "fixed\n"})
    code, out = sync(repo, monkeypatch, capsys, "--push")
    assert code == 0 and out.count(": pushed") == 2
    for name in ("insurance", "health"):
        assert repo.file(f"industry/{name}", "agent.py") == "fixed" and f"name: {name}" in repo.file(f"industry/{name}", f"industries/{name}/pack.yaml")
    assert sync(repo, monkeypatch, capsys, "--push")[1].count("up to date") == 2


def test_without_push_nothing_leaves_the_machine(repo, monkeypatch, capsys):
    repo.on("main", {"agent.py": "fixed\n"})
    code, out = sync(repo, monkeypatch, capsys)
    assert code == 0 and "not pushed" in out and repo.file("industry/health", "agent.py") == "v1"


def test_a_conflict_or_forbidden_change_leaves_that_branch_alone_and_the_others_go_on(repo, monkeypatch, capsys):
    repo.on("industry/insurance", {"agent.py": "changed on the branch\n"})
    repo.on("main", {"agent.py": "fixed\n"})
    before = repo.git("rev-parse", "origin/industry/insurance")
    code, out = sync(repo, monkeypatch, capsys, "--push")
    assert code == 1 and "industry/insurance: needs a person - merge conflict: agent.py" in out and "industry/health: pushed" in out
    repo.git("fetch", "-q")
    assert repo.git("rev-parse", "origin/industry/insurance") == before


def test_a_forbidden_change_without_a_conflict_is_found_too(repo, monkeypatch, capsys):
    repo.on("industry/insurance", {"own_fix.py": "x\n"})
    repo.on("main", {"agent.py": "fixed\n"})
    code, out = sync(repo, monkeypatch, capsys, "--push", "--only", "insurance")
    assert code == 1 and "own_fix.py" in out and repo.file("industry/insurance", "agent.py") == "v1"


def test_failing_tests_stop_the_push_and_know_their_industry(repo, monkeypatch, capsys):
    repo.on("main", {"agent.py": "fixed\n", "t.py": "import os, sys; sys.exit(os.environ['INDUSTRY'] == 'health')\n"})
    code, out = sync(repo, monkeypatch, capsys, "--push", "--test", f"{PY} t.py")
    assert code == 1 and "industry/health: needs a person - tests failed" in out and "industry/insurance: pushed" in out
    assert repo.file("industry/health", "agent.py") == "v1"


def test_work_in_the_checkout_is_not_touched(repo, monkeypatch, capsys):
    repo.on("main", {"agent.py": "fixed\n"})
    (repo.path / "agent.py").write_text("my unsaved work", encoding="utf-8")
    sync(repo, monkeypatch, capsys, "--push")
    assert (repo.path / "agent.py").read_text(encoding="utf-8") == "my unsaved work" and repo.git("branch", "--show-current") == "main"
