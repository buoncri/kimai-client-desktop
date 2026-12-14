"""Verifica chiusura task: ledger, report, review, git status."""

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path


def check_closure(
    ledger: Path,
    task: int,
    last_commit: str | None,
    require_clean_git: bool,
    repo: Path,
) -> list[str]:
    """Restituisce la lista di problemi (vuota = ok)."""
    problems: list[str] = []

    # 1. Riga "Task N: complete" nel ledger
    text = ledger.read_text(encoding="utf-8")
    pattern = rf"^Task {task}: complete"
    if not re.search(pattern, text, re.MULTILINE):
        problems.append(f"ledger: nessuna riga 'Task {task}: complete'")

    # 4. last_commit deve comparire nella riga complete (se fornito)
    if last_commit is not None:
        if not re.search(
            rf"^Task {task}: complete.*{re.escape(last_commit)}",
            text,
            re.MULTILINE,
        ):
            problems.append(
                f"ledger: riga complete non contiene il commit {last_commit}"
            )

    # 2. Esistono task-N-report.md e task-N-review.diff
    base = ledger.parent / f"task-{task}-report.md"
    rev = ledger.parent / f"task-{task}-review.diff"
    if not base.exists():
        problems.append(f"file mancante: {base.name}")
    if not rev.exists():
        problems.append(f"file mancante: {rev.name}")
    
    # Controlla che i file non siano vuoti
    if base.exists():
        if base.stat().st_size == 0:
            problems.append(f"file vuoto: {base.name}")
    if rev.exists():
        if rev.stat().st_size == 0:
            problems.append(f"file vuoto: {rev.name}")

    # 3. Git status pulito
    if require_clean_git:
        try:
            result = subprocess.run(
                ["git", "status", "--porcelain"],
                cwd=str(repo),
                capture_output=True,
                text=True,
                check=False,
            )
            lines = result.stdout.strip().splitlines()
            # Ignora le righe untracked (??)
            modified_lines = [l for l in lines if not l.startswith("??")]
            if modified_lines:
                problems.append(
                    f"git status non pulito ({len(modified_lines)} righe modificate/tracked)"
                )
        except FileNotFoundError:
            problems.append("git non trovato nel repo")

    return problems


def main(argv: list[str] | None = None) -> int:
    """CLI: --ledger, --task (obbligatori), --last-commit, --repo, --no-clean-git."""
    parser = argparse.ArgumentParser(description="Verifica chiusura task")
    parser.add_argument("--ledger", required=True, type=Path, help="Path al progress.md")
    parser.add_argument("--task", required=True, type=int, help="Numero task")
    parser.add_argument("--last-commit", default=None, help="SHA del commit")
    parser.add_argument("--repo", type=Path, default=Path.cwd(), help="Percorso repo")
    parser.add_argument(
        "--no-clean-git", action="store_true", help="Non verificare git status"
    )
    args = parser.parse_args(argv)

    problems = check_closure(
        ledger=args.ledger,
        task=args.task,
        last_commit=args.last_commit,
        require_clean_git=not args.no_clean_git,
        repo=args.repo,
    )

    if problems:
        for p in problems:
            print(p)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
