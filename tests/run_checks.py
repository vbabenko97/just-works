"""Run local source checks from the owner's terminal, without an installed plugin."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GROUPS = (
    "tests/install",
    "tests/reliability",
    "tests/skills",
    "plugins/reliability/tests",
)
LIVE_CHECK = ROOT / "plugins/reliability/tests/test_manifest_cache_parity.py"
OWNER_POLICY = ROOT / "tests/reliability/test_owner_policy.py"


def run_suite(path: Path) -> bool:
    # Do not let a parent Git invocation or client session redirect a fixture
    # to the user's repository, plugin installation, data or trace.
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(("GIT_", "CODEX_", "CLAUDE_", "RELIABILITY_"))
    }
    with tempfile.TemporaryDirectory(prefix="just-works-check-") as home:
        env.update(HOME=home, PYTHONDONTWRITEBYTECODE="1")
        if path == OWNER_POLICY:
            # The pinned owner test finds rules.py through the Claude registry.
            # Compare the checkout's actual tuples, even on a clean machine.
            registry = Path(home) / ".claude/plugins/installed_plugins.json"
            registry.parent.mkdir(parents=True)
            entry = {"installPath": str(ROOT / "plugins/reliability")}
            registry.write_text(
                json.dumps({"plugins": {"reliability@just-works": [entry]}}),
                encoding="utf-8",
            )
        result = subprocess.run(
            [sys.executable, str(path)],
            cwd=ROOT,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            check=False,
        )
    label = path.relative_to(ROOT)
    if result.returncode:
        print(f"FAIL  {label} (exit {result.returncode})\n{result.stdout}", flush=True)
        return False
    last = result.stdout.rstrip().splitlines()
    print(f"ok    {label}  {last[-1] if last else ''}", flush=True)
    return True


def main() -> int:
    suites = []
    for group in GROUPS:
        files = sorted(
            path for path in (ROOT / group).glob("test_*.py") if path != LIVE_CHECK
        )
        if not files:
            sys.exit(f"No source tests found in {group}")
        suites.extend(files)
    passed = sum(run_suite(path) for path in suites)
    print(f"\n{passed}/{len(suites)} source suites passed")
    return int(passed != len(suites))


if __name__ == "__main__":
    raise SystemExit(main())
