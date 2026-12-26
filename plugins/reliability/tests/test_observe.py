"""Verify the trace against decisions made by the Bash guard."""

from __future__ import annotations

import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "hooks"))
import guard_bash
import observe


class TraceTests(unittest.TestCase):
    def test_paths_distinguish_installed_and_checkout_copies(self) -> None:
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.dict(os.environ, {"CODEX_HOME": "", "CLAUDE_CONFIG_DIR": ""}),
        ):
            home = Path(directory)
            alias = home / "alias"
            alias.symlink_to(home, target_is_directory=True)
            for client in ("claude", "codex"):
                file = (
                    alias
                    / f".{client}/plugins/cache/just-works/reliability/local/hooks/observe.py"
                )
                self.assertEqual(client, observe.cache_location(file, home=alias))
            self.assertIsNone(
                observe.cache_location(home / "project/hooks/observe.py", home=home)
            )
            self.assertIsNone(
                observe.cache_location(home / ".codex/plugins/cache-old/a", home=home)
            )

    def test_rejection_advice_matches_the_layer(self) -> None:
        for layer, phrase in (
            ("policy", "this repository's policy"),
            ("universal", "this universal rule"),
        ):
            with self.subTest(layer=layer), redirect_stdout(io.StringIO()) as output:
                guard_bash.emit("deny", "fixture", layer)
                decision = json.loads(output.getvalue())["hookSpecificOutput"]
                reason = decision["permissionDecisionReason"]
                self.assertIn(f"[reliability/{layer}]", reason)
                self.assertIn(phrase, reason)
                self.assertNotIn("outside Claude", reason)

    def test_decision_and_origin_are_recorded_without_running_the_input(self) -> None:
        cases = [
            ("print(42)", "allow"),
            ("open('out', 'w').write('ok')", "allow"),
            ("open('out', 'w'); os.chmod('out', 0o600)", "deny"),
            ("open('out', 'w'); os.symlink('a', 'b')", "deny"),
            ("open('out', 'w'); subprocess.run(['name'])", "deny"),
            ("open(subprocess.check_output(['name']), 'w')", "deny"),
            ("open('out', 'w').write(requests.get(url).text)", "deny"),
        ]
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            cache = home / "custom/plugins/cache/plugin/local"
            trace = home / "trace.jsonl"
            env = {
                "CLAUDE_PROJECT_DIR": directory,
                "CODEX_HOME": str(home / "custom"),
                "RELIABILITY_DATA_DIR": str(home / "data"),
            }
            with (
                patch.dict(os.environ, env),
                patch.object(observe, "TRACE", trace),
                patch.object(observe, "__file__", str(cache / "hooks/observe.py")),
                patch.object(observe.paths, "installed_revision", return_value="local"),
            ):
                for program, expected in cases:
                    payload = {
                        "hook_event_name": "PreToolUse",
                        "tool_name": "Bash",
                        "cwd": directory,
                        "tool_input": {"command": f'python3 -c "{program}"'},
                    }
                    output = io.StringIO()
                    with (
                        patch("sys.stdin", io.StringIO(json.dumps(payload))),
                        redirect_stdout(output),
                    ):
                        self.assertEqual(0, guard_bash.main())
                    result = json.loads(output.getvalue())
                    if expected == "deny":
                        self.assertEqual(
                            "deny", result["hookSpecificOutput"]["permissionDecision"]
                        )
                    else:
                        self.assertEqual({}, result)
            records = [json.loads(line) for line in trace.read_text().splitlines()]
            self.assertEqual([x[1] for x in cases], [r["decision"] for r in records])
            for row in records:
                self.assertEqual("codex", row["cache_location"])
                self.assertTrue(row["under_cache"])
                self.assertEqual("local", row["revision"])
                self.assertFalse(row["revision_is_git_oid"])
                if row["decision"] == "deny":
                    self.assertEqual("universal", row["layer"])


if __name__ == "__main__":
    unittest.main()
