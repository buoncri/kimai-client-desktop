import subprocess
from pathlib import Path
from tools.check_task_closure import check_closure, main

LEDGER_OK = """Task 1: base abc
Task 1: complete (commit abc123, review clean)
Task 2: base abc123
"""
LEDGER_NO_COMPLETE = """Task 1: base abc
Task 2: base abc123
"""

def _ledger(tmp_path: Path, content: str) -> Path:
    p = tmp_path / "progress.md"
    p.write_text(content, encoding="utf-8")
    (tmp_path / "task-1-report.md").write_text("r", encoding="utf-8")
    (tmp_path / "task-1-review.diff").write_text("d", encoding="utf-8")
    return p

def test_complete_ledger_returns_no_problems(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert check_closure(_ledger(tmp_path, LEDGER_OK), 1, None, False, tmp_path) == []

def test_missing_complete_line_is_reported(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    problems = check_closure(_ledger(tmp_path, LEDGER_NO_COMPLETE), 1, None, False, tmp_path)
    assert any("complete" in p for p in problems)

def test_missing_report_and_review_are_reported(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    led = _ledger(tmp_path, LEDGER_OK)
    (tmp_path / "task-1-report.md").unlink()
    (tmp_path / "task-1-review.diff").unlink()
    problems = check_closure(led, 1, None, False, tmp_path)
    assert any("report" in p for p in problems)
    assert any("review" in p for p in problems)

def test_complete_line_matches_exact_task_number(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    led = _ledger(tmp_path, "Task 11: complete (commit x)\n")
    problems = check_closure(led, 1, None, False, tmp_path)
    assert any("complete" in p for p in problems)

def test_multiple_complete_lines_are_accepted(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    led = _ledger(tmp_path, LEDGER_OK + "Task 1: complete (commit def456)\n")
    assert check_closure(led, 1, None, False, tmp_path) == []

def test_untracked_files_do_not_fail_clean_git(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "nota-non-committata.md").write_text("x", encoding="utf-8")
    assert check_closure(_ledger(tmp_path, LEDGER_OK), 1, None, True, tmp_path) == []

def test_tracked_modification_fails_clean_git(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "README.md").write_text("modificato", encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=tmp_path)
    subprocess.run(["git", "add", "README.md"], cwd=tmp_path)
    subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t",
                    "commit", "-qm", "base"], cwd=tmp_path)
    (tmp_path / "README.md").write_text("cambiato", encoding="utf-8")
    problems = check_closure(_ledger(tmp_path, LEDGER_OK), 1, None, True, tmp_path)
    assert any("git" in p for p in problems)

def test_last_commit_must_appear_in_complete_line(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    problems = check_closure(_ledger(tmp_path, LEDGER_OK), 1, "ffffffff", False, tmp_path)
    assert any("commit" in p for p in problems)

def test_cli_exit_codes(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    led = _ledger(tmp_path, LEDGER_OK)
    assert main(["--ledger", str(led), "--task", "1", "--no-clean-git"]) == 0
    led2 = _ledger(tmp_path, LEDGER_NO_COMPLETE)
    assert main(["--ledger", str(led2), "--task", "1", "--no-clean-git"]) == 1
    assert "complete" in capsys.readouterr().out
