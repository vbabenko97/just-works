"""Static and SQLite regression checks for the state-modeling skill.

Standard library only. The SQLite test checks the documented conditional-write
property; it does not execute PostgreSQL, agent evaluations, or language builds.
"""

from __future__ import annotations

import json
import re
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SKILL = "state-modeling"
CLAUDE = REPO / ".claude" / "skills" / SKILL
CODEX = REPO / ".codex" / "skills" / SKILL
CHECKS: list[tuple[bool, str]] = []


def check(ok: bool, label: str) -> None:
    CHECKS.append((ok, label))
    print(f"{'ok  ' if ok else 'FAIL'}  {label}")


def tree(root: Path) -> dict[str, bytes]:
    return {
        str(path.relative_to(root)): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file() and path.name != ".DS_Store"
    }


def transition_sql(reference: str, event: str) -> str:
    """Keep the documented predicates and adapt only PostgreSQL syntax for SQLite."""
    match = re.search(
        rf"^-- {event}:[^\n]*\n(UPDATE jobs\b[^;]*;)", reference, re.MULTILINE
    )
    if not match:
        raise ValueError(f"Missing SQL for {event}")
    sql = match[1].replace("now() + interval '10 minutes'", "now() + 600")
    return re.sub(r"\$(\d+)", r"?\1", sql)


def test_retry_attempt_guards() -> None:
    reference = (CLAUDE / "references/persistence.md").read_text(encoding="utf-8")
    start, succeed, fail, time_out, retry = (
        transition_sql(reference, event)
        for event in ("start", "succeed", "fail", "time_out", "retry")
    )
    with closing(sqlite3.connect(":memory:")) as connection:
        now = 0
        connection.create_function("now", 0, lambda: now)
        execute = connection.execute
        execute(
            "CREATE TABLE jobs (id TEXT PRIMARY KEY, status TEXT, attempt INTEGER, "
            "started_at INTEGER, deadline_at INTEGER, result_url TEXT, error TEXT)"
        )
        execute("INSERT INTO jobs (id, status, attempt) VALUES ('job', 'queued', 0)")
        check(
            execute(start, ("job",)).fetchall() == [(1,)],
            "first claim returns attempt 1",
        )
        now = 601
        check(execute(time_out, ("job", 1)).rowcount == 1, "first attempt times out")
        check(execute(retry, ("job", 3)).rowcount == 1, "retry requeues the job")
        check(execute(start, ("job",)).fetchall() == [(2,)], "retry returns attempt 2")
        check(
            execute(time_out, ("job", 2)).rowcount == 0, "new deadline is still ahead"
        )
        # Make both attempts old enough that only the attempt guard can reject a stale timer.
        now = 1202
        check(execute(time_out, ("job", 1)).rowcount == 0, "stale timeout is rejected")
        check(
            execute(succeed, ("job", "old", 1)).rowcount == 0,
            "stale success is rejected",
        )
        check(
            execute(fail, ("job", "old", 1)).rowcount == 0, "stale failure is rejected"
        )
        check(
            execute("SELECT status, attempt, result_url, error FROM jobs").fetchall()
            == [("running", 2, None, None)],
            "stale callbacks leave the current attempt intact",
        )
        execute("SAVEPOINT claimed")
        check(
            execute(succeed, ("job", "result", 2)).rowcount == 1,
            "current success applies",
        )
        check(
            execute(succeed, ("job", "result", 2)).rowcount == 0, "duplicate is ignored"
        )
        execute("ROLLBACK TO claimed")
        check(
            execute(fail, ("job", "failed", 2)).rowcount == 1, "current failure applies"
        )


def main() -> int:
    check(CLAUDE.is_dir() and CODEX.is_dir(), "both skill copies exist")
    check(tree(CLAUDE) == tree(CODEX), "Claude and Codex copies are byte-identical")

    python_reference = (CLAUDE / "references" / "python.md").read_text(encoding="utf-8")
    csharp_reference = (CLAUDE / "references" / "csharp.md").read_text(encoding="utf-8")
    typescript_reference = (CLAUDE / "references" / "typescript.md").read_text(
        encoding="utf-8"
    )
    persistence = (CLAUDE / "references" / "persistence.md").read_text(encoding="utf-8")
    skill = (CLAUDE / "SKILL.md").read_text(encoding="utf-8")
    evals = json.loads((CLAUDE / "evals" / "evals.json").read_text(encoding="utf-8"))

    check(
        "Succeed:\n    attempt: int" in python_reference, "Python events carry attempts"
    )
    check(
        "async def complete(self, job_id: str, attempt: int" in python_reference,
        "Python store guards completion by attempt",
    )
    check(
        "Succeed(int Attempt, Uri ResultUrl)" in csharp_reference,
        "C# events carry attempts",
    )
    check("s.Attempt == r.Attempt" in csharp_reference, "C# transition checks attempts")
    check(
        "readonly type: 'succeed'; readonly attempt: number" in typescript_reference,
        "TypeScript events carry attempts",
    )
    check(
        "event.attempt === job.attempt" in typescript_reference,
        "TypeScript transition checks attempts",
    )
    check(
        "AND attempt = $3" in persistence, "PostgreSQL completion writes check attempts"
    )
    check(
        "succeed(attempt)" in skill and "time_out(attempt)" in skill,
        "state table names attempt guards",
    )
    case_three = next(case for case in evals["evals"] if case["id"] == 3)
    check(
        "attempt or lease" in "\n".join(case_three["expectations"]),
        "evaluation covers stale retry callbacks",
    )

    test_retry_attempt_guards()
    failed = [label for ok, label in CHECKS if not ok]
    print(f"\n{len(CHECKS) - len(failed)}/{len(CHECKS)} passed")
    if failed:
        print("failed:", ", ".join(failed), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
