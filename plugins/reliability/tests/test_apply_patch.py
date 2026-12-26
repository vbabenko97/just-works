"""Exercise the Codex PreToolUse payload without applying a patch to disk."""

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
import guard_common
import paths
from _fixture import VALID_MANIFEST, build


def command(body: str) -> str:
    return f"*** Begin Patch\n{body}\n*** End Patch"


class PatchTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.repo = build(self.root, "repo", VALID_MANIFEST, git_init=False)
        self.trace = self.root / "trace.jsonl"
        self.enterContext(patch.object(guard_common.observe, "TRACE", self.trace))
        self.enterContext(
            patch.dict(
                os.environ,
                {
                    "HOME": str(self.root),
                    "CLAUDE_PROJECT_DIR": "",
                    "RELIABILITY_DATA_DIR": str(self.root / "data"),
                },
            )
        )

    def guard(self, text: object, **extra) -> str:
        payload = {
            "hook_event_name": "PreToolUse",
            "cwd": str(self.repo),
            "tool_name": "apply_patch",
            "tool_input": {"command": text},
            **extra,
        }
        output = io.StringIO()
        with (
            patch("sys.stdin", io.StringIO(json.dumps(payload))),
            redirect_stdout(output),
        ):
            self.assertEqual(0, guard_common.main())
        result = json.loads(output.getvalue())
        if result == {}:
            return ""
        decision = result["hookSpecificOutput"]
        self.assertEqual("PreToolUse", decision["hookEventName"])
        self.assertEqual("deny", decision["permissionDecision"])
        return decision["permissionDecisionReason"]

    def test_all_operations_and_both_rename_paths(self) -> None:
        for body in (
            "*** Add File: .claude/settings.json\n+{}",
            "*** Delete File: .claude/allowed-scripts.json",
            "*** Update File: .claude/settings.local.json\n@@\n-old\n+new",
            "*** Update File: .claude/settings.json\n*** Move to: ok\n@@\n-old\n+new",
            "*** Update File: ok\n*** Move to: .claude/hooks/run\n@@\n-old\n+new",
            f"*** Delete File: {self.root}/.claude/settings.json",
            "*** Add File: notes\n+ok\n  *** Delete File: .claude/reliability-policy.json",
        ):
            with self.subTest(body=body):
                self.assertIn("[reliability/universal]", self.guard(command(body)))

    def test_policy_applies_to_the_whole_patch_and_paths_relative_to_cwd(self) -> None:
        body = "*** Update File: a\n@@\n-a\n+b\n*** Delete File: ../tools/sacred.py"
        reason = self.guard(command(body), cwd=str(self.repo / "tools"))
        self.assertIn("[reliability/policy]", reason)
        self.assertIn("tools/sacred.py", reason)
        self.assertIn(
            "scripts/verify/",
            self.guard(
                command(
                    "*** Update File: old\n*** Move to: scripts/verify/new\n@@\n-a\n+b"
                )
            ),
        )

    def test_ordinary_content_is_not_a_header_and_does_not_enter_the_trace(
        self,
    ) -> None:
        body = (
            "*** Environment ID: local\n*** Add File: docs/юзер guide.md\n+private-example\n"
            "+*** Delete File: .claude/settings.json\n*** Update File: old\n"
            "*** Move to: new file\n@@\n *** Add File: .claude/settings.json\n"
            "-*** Move to: .claude/hooks/x\n+ok\n*** End of File\n*** Delete File: unused"
        )
        text = command(body).replace("\n", "\r\n")
        self.assertEqual(
            ["docs/юзер guide.md", "old", "new file", "unused"],
            guard_common.patch_paths({"command": text}),
        )
        self.assertEqual("", self.guard(text))
        trace = self.trace.read_text()
        self.assertEqual("PreToolUse:paths", json.loads(trace)["label"])
        self.assertNotIn("private-example", trace)

    def test_heredoc_and_symlink(self) -> None:
        (self.repo / "link").symlink_to(self.repo / ".claude/settings.json")
        text = command("*** Update File: link\n@@\n-old\n+new")
        reason = self.guard(f"<<'EOF'\n{text}\nEOF")
        self.assertIn(".claude/settings.json", reason)

    def test_protected_directory_entries_remain_protected_when_symlinked(self) -> None:
        ordinary = self.repo / "README.md"
        (self.repo / ".claude/settings.json").symlink_to(ordinary)
        (self.repo / "config").symlink_to(
            self.repo / ".claude", target_is_directory=True
        )
        (self.repo / "scripts/verify/link").symlink_to(ordinary)
        for path, layer in (
            (".claude/settings.json", "universal"),
            ("config/settings.json", "universal"),
            ("scripts/verify/link", "policy"),
        ):
            with self.subTest(path=path):
                reason = self.guard(command(f"*** Delete File: {path}"))
                self.assertIn(f"[reliability/{layer}]", reason)
        self.assertEqual(
            "", self.guard(command("*** Update File: README.md\n@@\n-a\n+b"))
        )

    def test_case_variants_follow_the_filesystem(self) -> None:
        policy = self.repo / ".claude/reliability-policy.json"
        variant = self.repo / ".CLAUDE/RELIABILITY-POLICY.JSON"
        folds_case = variant.exists() and variant.samefile(policy)
        (self.repo / "config").symlink_to(
            self.repo / ".claude", target_is_directory=True
        )
        for body, layer in (
            ("*** Delete File: .CLAUDE/RELIABILITY-POLICY.JSON", "universal"),
            ("*** Add File: .claude/SETTINGS.local.Json\n+{}", "universal"),
            ("*** Add File: config/SETTINGS.JSON\n+{}", "universal"),
            (
                f"*** Delete File: {self.root}/REPO/.CLAUDE/RELIABILITY-POLICY.JSON",
                "universal",
            ),
            (f"*** Add File: {self.root}/.CLAUDE/SETTINGS.JSON\n+{{}}", "universal"),
            ("*** Update File: TOOLS/SACRED.PY\n*** Move to: ok\n@@\n-a\n+b", "policy"),
            (
                "*** Update File: ok\n*** Move to: SCRIPTS/VERIFY/new\n@@\n-a\n+b",
                "policy",
            ),
        ):
            with self.subTest(body=body):
                reason = self.guard(command(body))
                if folds_case:
                    self.assertIn(f"[reliability/{layer}]", reason)
                else:
                    self.assertEqual("", reason)
        for path in (".claude/settings.JSON.old", "SCRIPTS/VERIFY-other/new"):
            self.assertEqual("", self.guard(command(f"*** Add File: {path}\n+ok")))
        if not folds_case:
            variant.parent.mkdir()
            variant.write_text("separate file")
            self.assertEqual("", self.guard(command(f"*** Delete File: {variant}")))
            self.assertIn(
                "universal", self.guard(command(f"*** Delete File: {policy}"))
            )

    def test_unidentifiable_targets_fail_closed(self) -> None:
        for malformed in (
            None,
            2,
            {},
            "",
            "not a patch",
            command(""),
            "*** Begin Patch\n*** Delete File: x",
            command("*** Add File: ok\n+hi\n*** Delete File: "),
            command("*** Update File: x\n*** Move to: \n@@\n+new"),
            command("*** Delete File: ok\n*** Unknown File: y"),
            command("*** Move to: x"),
            command("*** Delete File: bad\0name"),
        ):
            with self.subTest(command=malformed):
                self.assertIn("cannot identify", self.guard(malformed))
        self.assertIn("cannot identify", self.guard(None, tool_input=["bad"]))

    def test_receipt_precedes_parsing_and_invalid_policy_refuses_mutation(self) -> None:
        reason = self.guard(None, session_id="s1", agent_id="a1", agent_type="worker")
        self.assertIn("contract not delivered", reason)
        broken = build(self.root, "invalid", "not JSON", git_init=False)
        reason = self.guard(command("*** Add File: a\n+ok"), cwd=str(broken))
        self.assertIn("policy configuration error", reason)

    def test_no_policy_and_explicit_root(self) -> None:
        plain = build(self.root, "plain", git_init=False)
        (plain / ".git").mkdir()
        cwd = str(plain / "tools")
        self.assertEqual("", self.guard(command("*** Delete File: sacred.py"), cwd=cwd))
        self.assertIn(
            "settings.json",
            self.guard(command("*** Delete File: ../.claude/settings.json"), cwd=cwd),
        )
        with patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(self.repo)}):
            self.assertEqual(str(self.repo), paths.project_dir(cwd))

    def test_other_tools_keep_their_own_input_shapes(self) -> None:
        self.assertEqual(
            "",
            self.guard(
                None,
                tool_name="Read",
                tool_input={
                    "file_path": ".claude/settings.json",
                },
            ),
        )
        self.assertIn(
            "settings.json",
            self.guard(
                None,
                tool_name="Edit",
                tool_input={
                    "file_path": ".claude/settings.json",
                },
            ),
        )


if __name__ == "__main__":
    unittest.main()
