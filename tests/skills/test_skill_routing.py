"""Check the routing instructions and client policies without calling a model."""

import json
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SHARED = ROOT / ".claude/skills"
OVERRIDES = ROOT / ".codex/skill-overrides"
MANUAL = {
    "goal",
    "independent-review-loop",
    "staged-docs",
    "github-presentation",
    "app-demo-agent",
    "demo-video",
    "voice-generation",
    "music-generation",
    "msca-pf-european-2026",
    "msca-pf-2026-reviewer",
}


def parse_metadata(files: dict[Path, str]) -> dict[Path, dict[str, object]]:
    """Parse all YAML in one process and keep filenames in parser errors."""
    sources = {
        str(path): frontmatter(text)[0] if path.suffix == ".md" else text
        for path, text in files.items()
    }
    result = subprocess.run(
        [
            "ruby",
            "-ryaml",
            "-rjson",
            "-e",
            """documents = JSON.parse(STDIN.read)
               documents.each { |path, text| documents[path] = YAML.safe_load(text, filename: path) }
               puts JSON.generate(documents)""",
        ],
        input=json.dumps(sources),
        encoding="utf-8",
        stdout=subprocess.PIPE,
        check=True,
        timeout=10,
    )
    metadata = {}
    for filename, fields in json.loads(result.stdout).items():
        if not isinstance(fields, dict):
            raise TypeError(f"Expected a YAML mapping in {filename}")
        metadata[Path(filename)] = fields
    return metadata


def frontmatter(text: str) -> tuple[str, str]:
    start, header, body = re.split(r"^---[ \t]*$", text, maxsplit=2, flags=re.MULTILINE)
    if start:
        raise ValueError("Expected YAML frontmatter at the start of the file")
    return header, body


def section(guide: str, heading: str) -> str:
    text = (ROOT / guide).read_text(encoding="utf-8")
    return text.split(f"\n## {heading}\n", 1)[1].split("\n## ", 1)[0].strip()


def routed_names() -> set[str]:
    rules = section("AGENTS.md", "Skills") + section("AGENTS.md", "Machine learning")
    return set(re.findall(r"`([a-z][a-z0-9-]+)`", rules))


def codex_package(name: str) -> Path:
    override = OVERRIDES / name
    return override if override.is_dir() else SHARED / name


def tool_names(value: object) -> set[str]:
    """Claude accepts comma-separated tools and YAML lists. A denial removes the whole tool."""
    entries = value.split(",") if isinstance(value, str) else value
    if not isinstance(entries, list):
        raise TypeError("Expected a tool list or a comma-separated string")
    return {entry.partition("(")[0].strip() for entry in entries}


class RoutingTests(unittest.TestCase):
    metadata: dict[Path, dict[str, object]]

    @classmethod
    def setUpClass(cls) -> None:
        paths = set((ROOT / ".claude/agents").glob("*-code-writer.md"))
        paths.add(ROOT / ".claude/agents/prompt-writer.md")
        for skill in SHARED.glob("*/SKILL.md"):
            name = skill.parent.name
            if name.startswith(".") or name.endswith("-workspace"):
                continue
            paths.add(skill)
            codex = codex_package(name)
            paths.add(codex / "SKILL.md")
            policy = codex / "agents/openai.yaml"
            if policy.exists():
                paths.add(policy)
        cls.metadata = parse_metadata({p: p.read_text(encoding="utf-8") for p in paths})

    def test_skill_headers_include_name_and_description(self) -> None:
        for path, header in self.metadata.items():
            if path.name == "SKILL.md":
                with self.subTest(path=path):
                    self.assertEqual(header.get("name"), path.parent.name)
                    description = header.get("description")
                    self.assertIsInstance(description, str)
                    self.assertTrue(description.strip())

    def test_codex_product_restrictions(self) -> None:
        # Codex discards the entire policy if a product fails to deserialize.
        supported = ("chatgpt", "CHATGPT", "codex", "CODEX", "atlas", "ATLAS")
        for path, fields in self.metadata.items():
            if path.name != "openai.yaml":
                continue
            with self.subTest(path=path):
                policy = fields.get("policy", {})
                self.assertIsInstance(policy, dict)
                products = policy.get("products", [])
                self.assertIsInstance(products, list)
                for product in products:
                    self.assertIn(product, supported)
                if products:
                    self.assertTrue("codex" in products or "CODEX" in products)

    def test_clients_share_routes(self) -> None:
        self.assertEqual(section("AGENTS.md", "Skills"), section("CLAUDE.md", "Skills"))

    def test_prompt_writers_can_choose_specialists_at_runtime(self) -> None:
        claude = ROOT / ".claude/agents/prompt-writer.md"
        header = self.metadata[claude]
        self.assertIn(
            "Skill",
            tool_names(header["tools"]) - tool_names(header.get("disallowedTools", [])),
        )
        self.assertFalse(header.get("skills"))
        _, body = frontmatter(claude.read_text(encoding="utf-8"))
        codex = (ROOT / ".codex/agents/prompt-writer.toml").read_text(encoding="utf-8")
        instructions = codex.split('developer_instructions = """', 1)[1].split(
            '"""', 1
        )[0]
        for text in (body, instructions):
            for name in ("prompting", "opus-5-6-prompting", "claude-science-prompting"):
                self.assertIn(f"`{name}`", text)
            self.assertIn("references/jinja-patterns.md", text)

    def test_minimal_coding_default_and_opt_out(self) -> None:
        path = SHARED / "minimal-coding/SKILL.md"
        _, body = frontmatter(path.read_text(encoding="utf-8"))
        self.assertIn("code changes by default", self.metadata[path]["description"])
        self.assertIn("current coding step only", body)
        self.assertIn("stop minimal-coding", body)
        rules = section("AGENTS.md", "Skills")
        self.assertRegex(rules, r"delegat.*minimal-coding: off.*opted out")
        for level in ("lite", "full", "ultra"):
            self.assertIn(level, rules)

    def test_claude_handoff_covers_skills_beyond_coding(self) -> None:
        rules = section("CLAUDE.md", "Skills")
        self.assertRegex(
            rules,
            r"any Claude Code agent without the Skill tool.*disabled.*opt-outs"
            r".*manual-only.*does not preload"
            r".*main session.*instructions in the assignment",
        )

    def test_code_writers_respect_minimal_coding_level_and_opt_out(self) -> None:
        for language in ("csharp", "flutter", "python", "react", "swift", "typescript"):
            writer = f"{language}-code-writer"
            with self.subTest(writer=writer, client="claude"):
                path = ROOT / f".claude/agents/{writer}.md"
                header = self.metadata[path]
                _, instructions = frontmatter(path.read_text(encoding="utf-8"))
                self.assertNotIn("minimal-coding", header["skills"])
                self.assertRegex(
                    instructions, r"minimal-coding: off.*skip `minimal-coding`"
                )
                allowed = tool_names(header["tools"])
                denied = tool_names(header.get("disallowedTools", []))
                if "Skill" in allowed - denied:
                    self.assertRegex(instructions, r"minimal-coding: off.*Skill tool")
                    self.assertIn("apply the assigned level", instructions)
                else:
                    self.assertIn(
                        "guidance from the assignment at the chosen level", instructions
                    )
                    self.assertNotIn("Skill tool", instructions)
            with self.subTest(writer=writer, client="codex"):
                agent = (ROOT / f".codex/agents/{writer}.toml").read_text(
                    encoding="utf-8"
                )
                instructions = agent.split('developer_instructions = """', 1)[1].split(
                    '"""', 1
                )[0]
                self.assertRegex(
                    instructions,
                    r"minimal-coding: off.*skip `minimal-coding`.*SKILL\.md.*apply the assigned level",
                )
                self.assertNotRegex(instructions, r"(?m)^(Apply |- ).*`minimal-coding`")

    def test_design_review_keeps_leakage_in_the_review(self) -> None:
        for guide in ("AGENTS.md", "CLAUDE.md"):
            with self.subTest(guide=guide):
                rules = section(guide, "Machine learning")
                self.assertRegex(rules, r"design reviews.*skip the experiment skills")
                self.assertIn("leakage as a design finding", rules)
                self.assertRegex(
                    rules,
                    r"evaluating a predictive model.*`ml-problem-and-data-audit` first",
                )

    def test_routed_packages_allow_automatic_selection(self) -> None:
        names = routed_names()
        required = {
            "minimal-coding",
            "python-coding",
            "typescript-coding",
            "react-coding",
            "state-modeling",
            "feature-driven-architecture-python",
            "ddd-architecture-python",
            "rest-api",
            "sql-assistant",
            "c4-architecture",
            "plantuml-diagramming",
            "ai-analyst-pipeline",
            "ml-system-design",
            "ml-system-design-review",
            "ai-stage-gate",
            "ml-problem-and-data-audit",
            "ml-experiment-protocol",
            "ml-provenance-and-handoff",
            "scikit-learn",
            "ticket-writing",
            "prompting",
            "opus-5-6-prompting",
            "claude-science-prompting",
            "human-writing",
            "lossless-doc-compress",
            "job-triage",
        }
        self.assertLessEqual(required, names)
        for name in sorted(names):
            with self.subTest(skill=name):
                self.check_invocation(name, manual=False)

    def test_explicit_workflows_stay_manual(self) -> None:
        for name in sorted(MANUAL):
            with self.subTest(skill=name):
                self.check_invocation(name, manual=True)

    def test_manual_policy_accepts_quoted_keys_comments_and_indentation(self) -> None:
        package = SHARED / "example"
        self.metadata = parse_metadata(
            {
                package / "SKILL.md": (
                    '---\nname: example\n"disable-model-invocation": true\n'
                    '"user-invocable": true # visible in the menu\n---\n'
                ),
                package / "agents/openai.yaml": (
                    'policy:\n    "allow_implicit_invocation": false # manual only\n'
                ),
            }
        )
        self.check_invocation("example", manual=True)

    def check_invocation(self, name: str, *, manual: bool) -> None:
        claude = SHARED / name
        codex = codex_package(name)
        header = self.metadata[claude / "SKILL.md"]
        self.assertIs(header.get("disable-model-invocation", False), manual, claude)
        if manual:
            self.assertIs(header.get("user-invocable", True), True, claude)
        metadata = codex / "agents/openai.yaml"
        policy = self.metadata.get(metadata, {}).get("policy", {})
        self.assertIsInstance(policy, dict, metadata)
        self.assertIs(
            policy.get("allow_implicit_invocation", True), not manual, metadata
        )


if __name__ == "__main__":
    unittest.main()
