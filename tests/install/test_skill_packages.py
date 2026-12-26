"""Exercise the source installers in disposable homes without touching live clients."""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SHARED = ROOT / ".claude/skills"
OVERRIDES = ROOT / ".codex/skill-overrides"
BASH = ("bash", "install.sh")
INSTALLERS = (BASH, ("node", "bin/cli.mjs"))


def files(root: Path) -> dict[str, tuple[bytes, int]]:
    return {
        path.relative_to(root).as_posix(): (
            hashlib.sha256(path.read_bytes()).digest(),
            path.stat().st_mode & 0o111,
        )
        for path in root.rglob("*")
        if path.is_file()
        and "__pycache__" not in path.parts
        and path.name not in {".DS_Store", ".gitignore"}
        and not path.name.endswith((".pyc", ".pyo"))
        and not (
            root.parent == SHARED
            and (
                path.match("goal/router.local.json")
                or path.is_relative_to(SHARED / "goal/logs")
                or path.match("msca-*/references/*-context.md")
                or path.match("msca-*/references/voice-profile.md")
            )
        )
    }


class SkillPackages(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory(prefix="skill installation ")
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)

    def make_source(self, *files: str) -> Path:
        source = self.base / "source"
        source.mkdir()
        shutil.copy2(ROOT / "install.sh", source)
        shutil.copytree(ROOT / "bin", source / "bin")
        for relative in files:
            target = source / ".claude/skills" / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("fixture")
        return source

    def run_installer(
        self,
        command: tuple[str, ...],
        home: Path,
        *options: str,
        source: Path = ROOT,
        failure: str = "",
        **env: str,
    ) -> str:
        home.mkdir(exist_ok=True)
        result = subprocess.run(
            [*command, *options],
            cwd=source,
            env=dict(os.environ, HOME=str(home), USERPROFILE=str(home), **env),
            capture_output=True,
            text=True,
            input="",
            timeout=90,
            check=False,
        )
        if failure:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(failure, result.stderr)
        else:
            self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def test_project_links_only_expose_shared_sources(self) -> None:
        view = ROOT / ".codex/skills"
        for entry in view.iterdir():
            if entry.name.startswith(".") or entry.name.endswith("-workspace"):
                continue
            self.assertTrue(entry.is_symlink(), entry)
            self.assertFalse(Path(os.readlink(entry)).is_absolute(), entry)
            self.assertEqual(entry.resolve(strict=True), SHARED / entry.name)
            self.assertTrue((entry / "SKILL.md").is_file(), entry)
        self.assertIn(
            "allow_implicit_invocation: false",
            (view / "staged-docs/agents/openai.yaml").read_text(),
        )
        self.assertIn(
            "disable-model-invocation: true",
            (SHARED / "staged-docs/SKILL.md").read_text(),
        )

    def test_both_installers_ship_every_package_and_only_touch_skills(self) -> None:
        names = {
            entry.parent.name
            for entry in SHARED.glob("*/SKILL.md")
            if not entry.parent.name.endswith("-workspace")
        }
        self.assertTrue(
            {"debt-and-obligation-prioritizer", "goal", "staged-docs"} <= names
        )
        for command in INSTALLERS:
            with self.subTest(installer=command[0]):
                home = self.base / command[0]
                for path in (
                    ".claude/agents/local.md",
                    ".claude/CLAUDE.md",
                    ".claude/CLAUDE-CHAT.md",
                    ".claude/settings.json",
                    ".claude/statusline-command.sh",
                    ".claude/commands/local.md",
                    ".codex/agents/local.toml",
                    ".codex/config.toml",
                    ".codex/hooks.json",
                    ".codex/AGENTS.md",
                    ".codex/prompts/local.md",
                    ".agents/skills/mine/SKILL.md",
                ):
                    target = home / path
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_text("untouched")
                manifest = home / ".just-works-manifest"
                previous = str(home / ".claude/agents/local.md")
                manifest.write_text(previous + "\n")
                before = files(home)
                self.run_installer(command, home, "--skills-only", "--dry-run")
                self.assertEqual(before, files(home))
                self.run_installer(command, home, "--skills-only", "--no-backup")
                owned = {previous}
                for side in (".claude", ".agents"):
                    root = home / side / "skills"
                    for name in names:
                        expected = SHARED / name
                        if side == ".agents" and (OVERRIDES / name).is_dir():
                            expected = OVERRIDES / name
                        package = root / name
                        self.assertFalse(package.is_symlink())
                        self.assertEqual(
                            files(expected), files(package), f"{side}/{name}"
                        )
                        owned.add(str(package))
                self.assertEqual(set(manifest.read_text().splitlines()), owned)
                self.assertNotIn(
                    "codex-review.py",
                    (home / ".agents/skills/goal/SKILL.md").read_text(),
                )
                self.assertTrue(
                    (home / ".claude/skills/goal/scripts/codex-review.py").is_file()
                )
                self.assertFalse((home / ".agents/skills/goal/scripts").exists())
                installed = files(home)
                for path, value in before.items():
                    if path != manifest.name:
                        self.assertEqual(installed[path], value, path)
                self.assertFalse(any("-workspace/" in path for path in installed))
                self.assertEqual(
                    {p for p in installed if "/skills/" not in p},
                    {p for p in before if "/skills/" not in p},
                )
                self.run_installer(command, home, "--check-skills")
                self.assertEqual(installed, files(home))
                self.assertFalse((home / "just-works-backups").exists())

    def test_same_second_backups_preserve_each_run_and_rotate_in_order(self) -> None:
        source = self.make_source("demo/SKILL.md")
        clock = self.base / "clock"
        clock.mkdir()
        date = clock / "date"
        date.write_text("#!/bin/sh\necho 20260102_030405\n")
        date.chmod(0o755)
        preload = clock / "fixed-time.cjs"
        preload.write_text(
            "global.Date = class extends Date { constructor() { super(2026, 0, 2, 3, 4, 5) } }\n"
        )
        for command in (
            BASH,
            ("node", "--require", str(preload), "bin/cli.mjs"),
        ):
            for mode in ("full", "skills-only"):
                with self.subTest(installer=command[0], mode=mode):
                    home = self.base / command[0] / mode
                    relative = Path(".agents/skills/demo/SKILL.md")
                    installed = home / relative
                    installed.parent.mkdir(parents=True)
                    backups = home / "just-works-backups"
                    args = ["--codex-only", "--skip-config"]
                    if mode == "skills-only":
                        backups /= mode
                        args.append("--skills-only")
                    manual = backups / "20200101_010203-000001" / "notes"
                    manual.parent.mkdir(parents=True)
                    manual.write_text("manual copy")
                    # Bash also rotates Node backups. By run five the original
                    # timestamp has been freed and must not be reused.
                    edits = []
                    for i in range(5):
                        edits.append("local edit" + "!" * i)
                        installed.write_text(edits[-1])
                        self.run_installer(
                            command if i < 3 else BASH,
                            home,
                            *args,
                            source=source,
                            PATH=f"{clock}{os.pathsep}{os.environ['PATH']}",
                        )
                        self.assertEqual(installed.read_text(), "fixture")
                        saved = sorted(backups.glob("20260102_030405*"))
                        self.assertEqual(
                            [(path / relative).read_text() for path in saved],
                            edits[-3:],
                        )
                        self.assertTrue(
                            manual.is_file(), "rotation removed a manual copy"
                        )

    def test_rotation_keeps_current_backup_after_clock_rollback(self) -> None:
        source = self.make_source("demo/SKILL.md")
        home = self.base / "home"
        relative = Path(".claude/skills/demo/SKILL.md")
        installed = home / relative
        installed.parent.mkdir(parents=True)
        installed.write_text("before rollback")
        backups = home / "just-works-backups/skills-only"
        (backups / "20990101_000000").mkdir(parents=True)
        self.run_installer(
            BASH,
            home,
            "--skills-only",
            "--claude-only",
            "--keep-backups",
            "1",
            source=source,
        )
        kept = list(backups.iterdir())
        self.assertEqual(len(kept), 1)
        self.assertEqual((kept[0] / relative).read_text(), "before rollback")

    def test_backup_failure_stops_before_changing_installed_files(self) -> None:
        source = self.make_source("demo/SKILL.md")
        for command in INSTALLERS:
            with self.subTest(installer=command[0]):
                home = self.base / command[0]
                installed = home / ".claude/skills/demo/SKILL.md"
                installed.parent.mkdir(parents=True)
                installed.write_text("local edit")
                (home / "just-works-backups").write_text("occupied")
                before = files(home)
                self.run_installer(
                    command,
                    home,
                    "--skills-only",
                    source=source,
                    failure="just-works-backups",
                )
                self.assertEqual(files(home), before)

    def test_retired_packages_survive_verification_until_pruned(self) -> None:
        source = self.make_source("demo/SKILL.md")
        for command in INSTALLERS:
            with self.subTest(installer=command[0]):
                home = self.base / command[0]
                root = home / ".agents/skills"
                retired = root / "demo-workspace"
                retired.mkdir(parents=True)
                (retired / "old.txt").write_text("kept")
                other = home / ".claude/skills/other"
                manifest = home / ".just-works-manifest"
                manifest.write_text(f"{other}\n{retired}\n{root / 'gone'}\n")
                install = ("--skills-only", "--codex-only", "--no-backup")
                check = ("--check-skills", "--codex-only")
                self.run_installer(command, home, *install, source=source)
                self.assertEqual(
                    set(manifest.read_text().splitlines()),
                    {str(other), str(retired), str(root / "demo")},
                )
                before = files(home)
                output = self.run_installer(command, home, *check, source=source)
                self.assertIn("demo-workspace", output)
                self.assertEqual(files(home), before)
                self.assertEqual((retired / "old.txt").read_text(), "kept")
                valid = manifest.read_text()
                manifest.write_text(valid + f"{root / 'demo'}\n")
                self.run_installer(
                    command, home, *check, source=source, failure="ownership differs"
                )
                manifest.write_text(valid)
                self.run_installer(BASH, home, *install, "--prune", source=source)
                self.assertFalse(retired.exists())
                self.assertEqual(
                    set(manifest.read_text().splitlines()),
                    {str(other), str(root / "demo")},
                )
                self.run_installer(command, home, *check, source=source)

    def test_existing_private_msca_files_stay_local(self) -> None:
        source = self.make_source(
            "msca-pf-test/SKILL.md",
            "msca-pf-test/references/rules.md",
            "msca-pf-test/references/voice-profile.md",
            "msca-pf-test/references/old-context.md",
            "msca-pf-local/SKILL.md",
        )
        for command in INSTALLERS:
            with self.subTest(installer=command[0]):
                home = self.base / command[0]
                root = home / ".agents/skills"
                private = (
                    "msca-pf-test/references/voice-profile.md",
                    "msca-pf-test/references/old-context.md",
                    "msca-pf-local/references/old-context.md",
                )
                for relative in private:
                    target = root / relative
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_text("local only")
                self.run_installer(
                    command, home, "--skills-only", "--no-backup", source=source
                )
                self.run_installer(command, home, "--check-skills", source=source)
                for relative in private:
                    self.assertEqual((root / relative).read_text(), "local only")
                    self.assertFalse((home / ".claude/skills" / relative).exists())
                for relative in (
                    "msca-pf-local/references/unexpected.md",
                    "msca-pf-test/references/nested/other-context.md",
                    "msca-pf-test/voice-profile.md",
                ):
                    extra = root / relative
                    extra.parent.mkdir(parents=True, exist_ok=True)
                    extra.write_text("unexpected")
                    self.run_installer(
                        command,
                        home,
                        "--check-skills",
                        source=source,
                        failure="Unexpected",
                    )
                    extra.unlink()

    def test_upgrade_verification_and_private_paths(self) -> None:
        source = self.make_source(
            "goal/SKILL.md",
            "goal/scripts/example.py",
            "goal/logs/out",
            "goal/router.local.json",
            "goal/scripts/__pycache__/example.pyc",
            "demo-workspace/SKILL.md",
            "demo-workspace/out",
            "msca-pf-test/SKILL.md",
            "msca-pf-test/references/private-context.md",
            "msca-pf-test/references/voice-profile.md",
        )
        (source / ".claude/skills/goal/scripts/example.py").chmod(0o755)
        for command in INSTALLERS:
            with self.subTest(installer=command[0]):
                home = self.base / command[0]
                root = home / ".agents/skills"
                backups = home / "just-works-backups"
                full = [backups / f"2020010{i}_000000" for i in range(1, 5)]
                for directory in full:
                    directory.mkdir(parents=True)
                    (directory / "config").write_text("full")
                installed = root / "goal/scripts/example.py"
                install = ("--skills-only", "--codex-only")
                check = ("--check-skills", "--codex-only")
                self.run_installer(command, home, *install, source=source)
                self.assertFalse((home / ".claude").exists())
                self.assertEqual(
                    set(files(root)),
                    {
                        "goal/SKILL.md",
                        "goal/scripts/example.py",
                        "msca-pf-test/SKILL.md",
                    },
                )
                self.assertFalse((installed.parent / "__pycache__").exists())
                # The source has only private inputs in this directory.
                references = root / "msca-pf-test/references"
                if references.exists():
                    references.rmdir()
                self.run_installer(command, home, *check, source=source)
                manifest = home / ".just-works-manifest"
                original = manifest.read_text()
                manifest.write_text(str(root / "goal") + "\n")
                self.run_installer(
                    command, home, *check, source=source, failure="ownership differs"
                )
                self.assertEqual(manifest.read_text(), str(root / "goal") + "\n")
                manifest.write_text(original)
                stamp = installed.stat().st_mtime_ns
                installed.write_text("changed")
                os.utime(installed, ns=(stamp, stamp))
                self.run_installer(
                    command, home, *check, source=source, failure="Content differs"
                )
                self.assertEqual(installed.read_text(), "changed")
                self.run_installer(command, home, *install, source=source)
                saved = list(
                    backups.glob("skills-only/*/.agents/skills/goal/scripts/example.py")
                )
                self.assertEqual([path.read_text() for path in saved], ["changed"])
                self.assertTrue(
                    all((path / "config").read_text() == "full" for path in full)
                )
                self.assertEqual(installed.read_text(), "fixture")
                installed.chmod(0o644)
                self.run_installer(
                    command, home, *check, source=source, failure="Executable flag"
                )
                installed.unlink()
                self.run_installer(
                    command, home, *check, source=source, failure="Missing"
                )
                self.run_installer(
                    command, home, *install, "--no-backup", source=source
                )
                stale = installed.with_name("retired.py")
                stale.write_text("user file")
                self.run_installer(
                    command, home, *check, source=source, failure="Unexpected"
                )
                self.run_installer(
                    command, home, "--skills-only", source=source, failure="Unexpected"
                )
                self.assertFalse((home / ".claude").exists())
                self.assertEqual(stale.read_text(), "user file")
                installed.unlink()
                installed.symlink_to(stale)
                self.run_installer(
                    command, home, *install, source=source, failure="Unsafe"
                )
                self.assertEqual(stale.read_text(), "user file")
                self.run_installer(
                    command,
                    home,
                    *check,
                    "--skip-skills-codex",
                    source=source,
                    failure="No skills selected",
                )

    def test_invalid_override_never_falls_back_to_the_other_client(self) -> None:
        source = self.make_source("demo/SKILL.md")
        (source / ".codex/skill-overrides/demo").mkdir(parents=True)
        for command in INSTALLERS:
            with self.subTest(installer=command[0]):
                home = self.base / command[0]
                self.run_installer(
                    command,
                    home,
                    "--skills-only",
                    source=source,
                    failure="Invalid skill override",
                )
                self.assertFalse(files(home))
                self.run_installer(
                    command, home, "--skills-only", "--claude-only", source=source
                )
                self.assertEqual(
                    (home / ".claude/skills/demo/SKILL.md").read_text(), "fixture"
                )
                self.assertFalse((home / ".agents").exists())


if __name__ == "__main__":
    unittest.main()
