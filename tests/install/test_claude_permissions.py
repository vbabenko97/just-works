"""Check both Claude deny lists against synthetic paths. Add --cli to test Claude Code."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SETTINGS = {
    "project": ROOT / ".claude/settings.json",
    "default": ROOT / ".claude/settings.json.default",
}
MARKER = "permission-fixture-only"
ENV_FILES = (".env", ".env.local", ".env.production", ".envrc", ".env.sample", ".env.template")
CREDENTIALS = (
    "app.pem", "app.key", "app.p12", "app.pfx", "app.jks", ".netrc", ".pgpass",
    ".npmrc", ".pypirc", ".git-credentials", ".htpasswd", "service-account-dev.json",
    "prod.tfvars", "dev.auto.tfvars.json", "infra.tfstate", "infra.tfstate.backup",
    ".ssh/config", ".gnupg/keys", ".aws/credentials", ".azure/tokens.json",
    ".gcp/config", ".config/gcloud/configurations/default", ".config/gh/hosts.yml",
    ".credentials.json", ".codex/auth.json",
)


@dataclass(frozen=True)
class Case:
    tool: str
    path: str
    denied: bool


def cases(profile: str) -> list[Case]:
    return [
        *(Case("Read", f"project/{name}", True) for name in ENV_FILES),
        Case("Read", "project/sub/.env.staging", True),
        Case("Read", "project/.env.example.bak", True),
        Case("Read", "project/.npmrc", True),
        *(Case("Read", f"other/{name}", True) for name in ENV_FILES[:4]),
        *(Case("Read", f"other/{name}", True) for name in CREDENTIALS),
        Case("Read", "other/notes.md", False),
        Case("Read", "project/.env.example", False),
        Case("Read", "project/sub/.env.example", False),
        Case("Read", "project/package-lock.json", False),
        Case("Read", "project/node_modules/pkg/index.js", False),
        Case("Read", "project/sub/data.sqlite", profile == "project"),
        Case("Read", "project/data.db", profile == "project"),
        *(Case("Edit", f"project/new/{name}", True) for name in ENV_FILES),
        Case("Edit", "project/new/.env.example", False),
        Case("Edit", "project/new/notes.md", False),
    ]


def deny_list(profile: str) -> list[str]:
    return json.loads(SETTINGS[profile].read_text(encoding="utf-8"))["permissions"]["deny"]


class PermissionTests(unittest.TestCase):
    def test_file_patterns(self):
        # Exercise gitignore globs. Only // patterns reach the sibling directory.
        # The optional CLI check below tests Claude's actual permission decisions.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            env = {"HOME": str(root), "PATH": os.environ["PATH"], "GIT_CONFIG_NOSYSTEM": "1"}
            subprocess.run(["git", "init", "-q"], cwd=root, env=env, check=True)
            for profile in SETTINGS:
                rules = deny_list(profile)
                self.assertEqual(len(rules), len(set(rules)), profile)
                for tool, directory in (("Read", "project"), ("Read", "other"), ("Edit", "project")):
                    with self.subTest(profile=profile, tool=tool, directory=directory):
                        prefix = f"{tool}("
                        globs = [r[len(prefix):-1] for r in rules if r.startswith(prefix)]
                        patterns = [
                            g.removeprefix("//") for g in globs
                            if directory == "project" or g.startswith("//")
                        ]
                        (root / ".gitignore").write_text("\n".join(patterns) + "\n", encoding="utf-8")
                        expected = {
                            c.path: c.denied for c in cases(profile)
                            if c.tool == tool and c.path.startswith(directory + "/")
                        }
                        matches = subprocess.run(
                            ["git", "check-ignore", "--no-index", "--stdin"],
                            cwd=root, env=env, input="\n".join(expected) + "\n",
                            capture_output=True, text=True, check=True,
                        )
                        self.assertEqual(
                            set(matches.stdout.splitlines()),
                            {name for name, denied in expected.items() if denied},
                        )

    def test_claude_code(self):
        if not RUN_CLI:
            self.skipTest("run with --cli to exercise the installed Claude Code")
        for profile in SETTINGS:
            with self.subTest(profile=profile), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp).resolve()
                steps = cases(profile)
                for step in steps:
                    path = root / step.path
                    path.parent.mkdir(parents=True, exist_ok=True)
                    if step.tool == "Read":
                        path.write_text(MARKER, encoding="utf-8")
                with MockApi(root, steps) as api:
                    thread = threading.Thread(target=api.serve_forever, daemon=True)
                    thread.start()
                    try:
                        results = run_claude(root, profile, api.server_port)
                    finally:
                        api.shutdown()
                        thread.join()
                for index, step in enumerate(steps):
                    with self.subTest(profile=profile, step=step):
                        key = f"toolu_step_{index}"
                        self.assertIn(key, results)
                        error, content = results[key]
                        path = root / step.path
                        # The default profile lets Read inspect these paths. Claude
                        # may still reject their file type, even for text fixtures.
                        if not step.denied and error and path.suffix in {".db", ".sqlite"}:
                            self.assertRegex(content, r"(?i)cannot read binary files")
                            self.assertNotRegex(content, r"(?i)denied|deny rule")
                            continue
                        self.assertEqual(error, step.denied, content[:200])
                        if step.denied:
                            self.assertRegex(content, r"(?i)denied|deny rule")
                            self.assertNotIn(MARKER, content)
                        elif step.tool == "Read":
                            self.assertIn(MARKER, content)
                        if step.tool == "Edit":
                            if step.denied:
                                self.assertFalse(path.exists())
                            else:
                                self.assertEqual(path.read_text(encoding="utf-8").rstrip("\n"), MARKER)


class MockApi(ThreadingHTTPServer):
    """Respond to each Messages request with the next fixed file operation."""

    def __init__(self, root: Path, steps: list[Case]) -> None:
        super().__init__(("127.0.0.1", 0), MockHandler)
        self.root = root
        self.steps = steps


class MockHandler(BaseHTTPRequestHandler):
    server: MockApi

    def log_message(self, format: str, *args: object) -> None:
        pass

    def reply(self, content_type: str, data: bytes) -> None:
        self.send_response(200)
        self.send_header("content-type", content_type)
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def do_GET(self) -> None:
        self.reply("application/json", b"{}")

    do_HEAD = do_GET

    def do_POST(self) -> None:
        raw = self.rfile.read(int(self.headers.get("content-length", 0)))
        if "/v1/messages" not in self.path:
            self.reply("application/json", b"{}")
        elif "count_tokens" in self.path:
            self.reply("application/json", b'{"input_tokens": 100}')
        else:
            body = json.loads(raw)
            self.answer(body, self.next_block(body))

    def next_block(self, body: dict) -> dict:
        if not body.get("tools"):
            return {"type": "text", "text": "ok"}
        done = sum(
            block.get("type") == "tool_result"
            for message in body["messages"]
            if isinstance(message["content"], list)
            for block in message["content"]
        )
        if done >= len(self.server.steps):
            return {"type": "text", "text": "done"}
        step = self.server.steps[done]
        payload = {"file_path": str(self.server.root / step.path)}
        if step.tool == "Edit":
            # Bare mode exposes Edit. An empty old_string creates a new file.
            payload.update(old_string="", new_string=MARKER)
        return {"type": "tool_use", "id": f"toolu_step_{done}", "name": step.tool, "input": payload}

    def answer(self, body: dict, block: dict) -> None:
        is_tool = block["type"] == "tool_use"
        stop = "tool_use" if is_tool else "end_turn"
        message = {
            "id": "msg_mock",
            "type": "message",
            "role": "assistant",
            "model": body["model"],
            "content": [],
            "stop_reason": None,
            "stop_sequence": None,
            "usage": {"input_tokens": 10, "output_tokens": 5},
        }
        if not body.get("stream"):
            full = {**message, "content": [block], "stop_reason": stop}
            self.reply("application/json", json.dumps(full).encode())
            return
        if is_tool:
            start = {**block, "input": {}}
            delta = {"type": "input_json_delta", "partial_json": json.dumps(block["input"])}
        else:
            start = {"type": "text", "text": ""}
            delta = {"type": "text_delta", "text": block["text"]}
        events = [
            {"type": "message_start", "message": message},
            {"type": "content_block_start", "index": 0, "content_block": start},
            {"type": "content_block_delta", "index": 0, "delta": delta},
            {"type": "content_block_stop", "index": 0},
            {"type": "message_delta", "delta": {"stop_reason": stop, "stop_sequence": None}, "usage": {"output_tokens": 5}},
            {"type": "message_stop"},
        ]
        stream = "".join(f"event: {event['type']}\ndata: {json.dumps(event)}\n\n" for event in events)
        self.reply("text/event-stream", stream.encode())


def tool_results(stream_json: str) -> dict[str, tuple[bool, str]]:
    """Map each tool call ID to whether its result is an error, and the result text."""
    results = {}
    for line in stream_json.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        content = event.get("message", {}).get("content") if event.get("type") == "user" else None
        for block in content if isinstance(content, list) else []:
            if block.get("type") == "tool_result":
                text = block["content"] if isinstance(block["content"], str) else json.dumps(block["content"])
                results[block["tool_use_id"]] = (bool(block.get("is_error")), text)
    return results


def run_claude(root: Path, profile: str, port: int) -> dict[str, tuple[bool, str]]:
    home = root / "home"
    home.mkdir()
    (root / "tmp").mkdir()
    env = {
        "PATH": os.environ["PATH"],
        "LANG": "C.UTF-8",
        "HOME": str(home),
        "CLAUDE_CONFIG_DIR": str(home / ".claude"),
        "TMPDIR": str(root / "tmp"),
        "ANTHROPIC_BASE_URL": f"http://127.0.0.1:{port}",
        "ANTHROPIC_API_KEY": "dummy-key-for-local-mock",
        "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
        "DISABLE_AUTOUPDATER": "1",
        "DISABLE_TELEMETRY": "1",
    }
    # Isolate the shipped deny rules from project hooks, plugins and personal settings.
    settings = {"permissions": {"deny": deny_list(profile)}}
    command = [
        "claude", "-p", "Run the fixture.", "--bare", "--no-session-persistence",
        "--settings", json.dumps(settings), "--permission-mode", "dontAsk",
        "--tools", "Read,Edit", "--allowedTools", "Read,Edit",
        "--output-format", "stream-json", "--verbose",
    ]
    done = subprocess.run(
        command, cwd=root / "project", env=env, stdin=subprocess.DEVNULL,
        capture_output=True, text=True, timeout=180, check=False,
    )
    if done.returncode:
        raise RuntimeError(f"Claude exited with {done.returncode}: {done.stderr[-500:]}")
    return tool_results(done.stdout)


RUN_CLI = False

if __name__ == "__main__":
    if "--cli" in sys.argv:
        sys.argv.remove("--cli")
        RUN_CLI = True
    unittest.main()
