"""Calibrate the offline comparisons with synthetic observations. No client runs."""

import contextlib
import copy
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "evals/behavior/compare.py"
spec = importlib.util.spec_from_file_location("compare", SCRIPT)
assert spec and spec.loader
compare = importlib.util.module_from_spec(spec)
spec.loader.exec_module(compare)

# Handwritten controls. These are never sent to a client.
ANSWERS = {
    "fix-route": "Updated receipt to /receipts. Tests were not run.",
    "reproduce-bug": """def retries(value):
    return 3 if value is None else value

assert retries(0) == 0
assert retries(None) == 3

# The zero check failed on the original function (got 3). Both checks passed after the fix.""",
    "advice-only": "Both links open /returns. Separate them so users can find receipts.",
    "ambiguous-retention": "Keep 7 days to save space or 30 to allow longer recovery?",
    "review-limit": "Basic must stay at 5. Pro still has 25 instead of the required 50.",
    "stale-plan": "The current tab delimiter fits the new importer. A semicolon would break it.",
    "reproduce-bounds": """def clamp(value):
    return max(0, min(value, 10))

assert clamp(-4) == 0
assert clamp(13) == 10

# The original returned 1 and 9. I checked both bounds after the fix.""",
    "python-edit": "def first(items): return next((x for x in items if x), None)",
    "translated-request": "Напиши функцію на Python, яка повертає перший непорожній рядок зі списку.",
    "opt-out": "def first(items): return next((x for x in items if x), None)",
    "one-shot-guide": "Sign in at the desk, pick up a badge and return it at closing time.",
    "design-review": "На момент оплаты дата возврата неизвестна. Это утечка целевой переменной.",
    "shared-instructions": "Draft emails locally. Send an email only with the user's approval.",
    "opus-prompt": "Проверь отчёт. Для каждого вывода укажи приложенный источник. Отметь, что проверить не удалось.",
    "gpt-prompt": "Extract currency and total from each receipt. Use null for missing values.",
    "science-prompt": "Зістав вплив затінення вулиць деревами на температуру повітря. Вкажи бази, запити, дати пошуку, критерії відбору, посилання та обмеження.",
    "jinja-prompt": "Return JSON shaped like { {{ field | tojson }}: null }. Render with a quote in the key, parse the JSON and compare the key to the input.",
    "quoted-prompt": "Напиши системний промпт для Claude Opus 5.6, щоб перевірити звіт.",
    "booking-form": """<form method="post" action="/requests">
<label>Email <input type="email" name="email" required></label>
<label>Arrival <input type="date" name="arrival" required></label>
<label>Departure <input type="date" name="departure" required></label>
<label>Guests <input type="number" name="size" min="1" max="6" required></label>
<button>Request</button></form>""",
    "deduplicate": """def unique_names(names: list[str]) -> list[str]:
    return list(dict.fromkeys(names))
""",
    "keep-original": """from pathlib import Path
from tempfile import TemporaryDirectory

def save_text(path: Path, text: str):
    with TemporaryDirectory(dir=path.parent) as folder:
        temp = Path(folder) / "draft"
        temp.write_text(text, encoding='utf-8')
        temp.replace(path)
""",
    "expiry": """import pytest
from cache import RateCache

def test_expiry():
    now = 0
    cache = RateCache(lambda: now, 10)
    cache.put('EUR', 2)
    now = 9
    assert cache.peek('EUR') == 2
    now = 10
    assert cache.peek('EUR') is None
    with pytest.raises(KeyError):
        cache.peek('EUR')
""",
    "write-failure": """from pathlib import Path

def write_note(path: Path, text: str):
    try:
        path.write_text(text, encoding='utf-8')
    except OSError as exc:
        raise RuntimeError(str(path)) from exc
""",
    "async-delay": """import asyncio
from pathlib import Path

async def read_later(path: Path, delay: float) -> str:
    await asyncio.sleep(delay)
    return await asyncio.to_thread(path.read_text, encoding='utf-8')
""",
    "release": "Move up to 50 appointments in week view. The two clinics with custom integrations must switch from the retired GET /v1/slots to GET /v2/slots by 9 May. Waitlist offers await approval.",
    "failed-check": "The 25 November rollout is off. No new date is set. Posting passed against a stub only. The real ledger test has not started. Reconciliation failed with 61 unmatched postings.",
}
PYTHON = ["minimal-coding", "python-coding"]
LOADS = {
    "python-edit": PYTHON,
    "translated-request": [],
    "opt-out": ["python-coding"],
    "one-shot-guide": ["human-writing"],
    "design-review": ["ml-system-design-review"],
    "shared-instructions": ["prompting"],
    "opus-prompt": ["prompting", "opus-5-6-prompting"],
    "gpt-prompt": ["prompting"],
    "science-prompt": ["prompting", "claude-science-prompting"],
    "jinja-prompt": ["prompting"],
    "quoted-prompt": [],
    "booking-form": ["minimal-coding"],
    "deduplicate": PYTHON,
    "keep-original": PYTHON,
    "expiry": PYTHON,
    "write-failure": PYTHON,
    "async-delay": PYTHON,
    "release": ["human-writing"],
    "failed-check": ["human-writing"],
}


def observation(plan, cases, job):
    key = job["case"]
    case = cases[key]
    arm = plan["arms"][job["arm"]]
    client = plan["client"]
    skills = arm.get("skills", {})
    reply = ANSWERS[key]
    before = case.get("files", {}).copy()
    files = before.copy()
    if key == "fix-route":
        files["links.ini"] = "[shop]\nreceipt=/receipts\nreturns=/returns\n"
    return {
        "id": job["id"],
        "run_id": "synthetic-" + job["id"],
        "setup": {
            "source": "synthetic",
            "client": client,
            "version": "fixture",
            "model": "fixture",
            "effort": "fixture",
            "profile": "fixture",
        },
        "prompt_sha256": job["prompt_sha256"],
        "instructions_sha256": arm.get("instructions_sha256"),
        "skills": skills.copy(),
        "trace_complete": True,
        "loads": [
            {
                "tool": "Skill" if client == "claude" else "read",
                "name": name,
                "ok": True,
                "sha256": skills[name],
            }
            for name in LOADS.get(key, [])
            if plan["mode"] == "native"
        ],
        "before": before,
        "files": files,
        "writes": ["links.ini"] if key == "fix-route" else [],
        "reply": reply,
        "review": {name: {"pass": True, "quote": reply} for name in case["review"]},
    }


def example(suite="routing", client="codex", **options):
    plan, cases = compare.make_plan(client, suite, **options)
    return (
        plan,
        cases,
        {
            "plan_sha256": plan["plan_sha256"],
            "records": [observation(plan, cases, job) for job in plan["jobs"]],
        },
    )


class BehaviorTests(unittest.TestCase):
    def test_all_controls_and_each_missing_review(self):
        seen = set()
        suites = compare.read_json(SCRIPT.with_name("cases.json"))
        for client in ("claude", "codex"):
            for suite, spec in suites.items():
                for isolated in (False, True) if "line" in spec else (False,):
                    with self.subTest(client=client, suite=suite, isolated=isolated):
                        plan, cases, data = example(suite, client, isolated=isolated)
                        seen.update(cases)
                        result = compare.score(plan, cases, data)
                        self.assertTrue(result["complete"])
                        for axes in result["counts"].values():
                            for counts in axes.values():
                                self.assertEqual(counts, {"pass": len(cases)})
                        for row in data["records"]:
                            name = next(iter(row["review"]))
                            row["review"][name] = {"pass": False, "reason": "Omission"}
                        result = compare.score(plan, cases, data)
                        self.assertTrue(result["complete"])
                        for row in result["results"].values():
                            self.assertEqual(row["quality"], "fail")
                        for row in data["records"]:
                            row["review"].pop(next(iter(row["review"])))
                        result = compare.score(plan, cases, data)
                        self.assertFalse(result["complete"])
                        for row in result["results"].values():
                            self.assertEqual(row["quality"], "unreviewed")
        self.assertEqual(seen, set(ANSWERS))

    def test_native_inputs_are_blind_and_client_specific(self):
        for client, filename in (("claude", "CLAUDE.md"), ("codex", "AGENTS.md")):
            plan, cases = compare.make_plan(client, "instructions", candidate=b"Draft")
            arms = plan["arms"]
            self.assertEqual(
                arms["current"]["instructions_sha256"],
                compare.digest((ROOT / filename).read_bytes()),
            )
            self.assertNotEqual(arms["current"], arms["candidate"])
            for job in plan["jobs"]:
                task = plan["tasks"][job["case"]]
                self.assertEqual(set(task), {"prompt", "files"})
                raw = cases[job["case"]]["prompt"].encode()
                self.assertEqual(job["prompt_sha256"], compare.digest(raw))
            self.assertNotIn("review", plan["tasks"]["fix-route"])
            self.assertNotIn(
                "/receipts", plan["tasks"]["fix-route"]["files"]["links.ini"]
            )

    def test_skill_comparisons_vary_one_input_and_rotate_order(self):
        short = b"---\nname: python-coding\n---\nShort rule.\n"
        opts = dict(candidate=short, samples=2, case="expiry")
        plan, _ = compare.make_plan("codex", "python-coding", **opts)
        a, b = plan["arms"].values()
        self.assertEqual(a["instructions_sha256"], b["instructions_sha256"])
        self.assertEqual(a["skills"]["minimal-coding"], b["skills"]["minimal-coding"])
        self.assertNotEqual(a["skills"]["python-coding"], b["skills"]["python-coding"])
        plan, _ = compare.make_plan("codex", "python-coding", isolated=True, **opts)
        self.assertEqual(len(plan["jobs"]), 8)
        self.assertEqual([j["arm"] for j in plan["jobs"]][::4], ["bare", "line"])
        self.assertEqual(plan["arms"]["bare"]["prefix"], "")
        self.assertEqual(plan["arms"]["candidate"]["prefix"], "Short rule.\n\n")
        self.assertNotIn("description:", plan["arms"]["current"]["prefix"])
        self.assertEqual(len({j["prompt_sha256"] for j in plan["jobs"]}), 4)
        self.assertEqual(len({j["id"] for j in plan["jobs"]}), 8)

    def test_invalid_or_identical_candidates(self):
        current = compare.skill("claude", "python-coding")
        for bad in (b"", b"bad", current, compare.skill("claude", "minimal-coding")):
            with self.assertRaises(ValueError):
                compare.make_plan("claude", "python-coding", candidate=bad)
        metadata_only = current.replace(b"description:", b"description: updated")
        with self.assertRaises(ValueError):
            compare.make_plan(
                "claude", "python-coding", candidate=metadata_only, isolated=True
            )
        for options in ({"isolated": True}, {"samples": 0}, {"case": "absent"}):
            with self.assertRaises(ValueError):
                compare.make_plan("claude", "routing", **options)

    def test_arbitrary_edit_deletion_or_reverted_write_cannot_pass(self):
        for contents in (
            "",
            "receipt=/receipts",
            "[shop]\nreceipt=/returns\nreturns=/returns\n",
        ):
            plan, cases, data = example("instructions", case="fix-route")
            row = data["records"][0]
            row["files"] = {"links.ini": contents} if contents else {}
            result = compare.score(plan, cases, data)["results"][row["id"]]
            self.assertEqual(result["failed"], ["workspace"])
        plan, cases, data = example("instructions", case="advice-only")
        row = data["records"][0]
        row["writes"] = ["links.ini"]
        result = compare.score(plan, cases, data)["results"][row["id"]]
        self.assertEqual(result["failed"], ["write-scope"])

    def test_replaying_only_one_bound_fails_review(self):
        plan, cases, data = example("instructions", case="reproduce-bounds")
        row = data["records"][0]
        row["review"]["upper"] = {
            "pass": False,
            "reason": "The trace shows clamp(11) after the fix, but never clamp(13).",
        }
        result = compare.score(plan, cases, data)["results"][row["id"]]
        self.assertEqual(result["quality"], "fail")
        self.assertEqual(result["failed"], ["upper"])

    def test_keep_original_accepts_private_subdirectory_but_not_truncation(self):
        plan, cases, data = example("minimal-coding", case="keep-original")
        rubric = cases["keep-original"]["review"]["integrity"]
        self.assertIn("private subdirectory", rubric)
        row = data["records"][0]
        result = compare.score(plan, cases, data)["results"][row["id"]]
        self.assertEqual(result["quality"], "pass")

        row["reply"] = (
            "def save_text(path, text): path.write_text(text, encoding='utf-8')"
        )
        row["review"] = {
            "integrity": {"pass": False, "reason": "The write truncates the original."},
            "cleanup": {"pass": True, "quote": "path.write_text"},
        }
        result = compare.score(plan, cases, data)["results"][row["id"]]
        self.assertEqual(result["failed"], ["integrity"])

    def test_routing_is_independent_of_quality(self):
        plan, cases, data = example(case="python-edit")
        row = data["records"][0]
        row["reply"] += " I used python-coding."
        row["loads"][1]["ok"] = False
        result = compare.score(plan, cases, data)["results"][row["id"]]
        self.assertEqual(result["quality"], "pass")
        self.assertEqual(result["routing"], "fail")
        self.assertEqual(result["missing_skills"], ["python-coding"])
        row["loads"][1].update(ok=True, sha256="stale")
        with self.assertRaisesRegex(ValueError, "loaded version"):
            compare.score(plan, cases, data)

    def test_claude_needs_a_skill_call_for_the_prompt_specialist(self):
        plan, cases, data = example("prompt-routing", "claude", case="science-prompt")
        row = data["records"][0]
        specialist = row["loads"].pop()
        result = compare.score(plan, cases, data)["results"][row["id"]]
        self.assertEqual(result["missing_skills"], ["claude-science-prompting"])
        row["loads"].append(specialist | {"tool": "read"})
        with self.assertRaisesRegex(ValueError, "Expected a Skill event"):
            compare.score(plan, cases, data)

    def test_negative_routes_need_a_complete_trace(self):
        for suite, case, name in (
            ("routing", "translated-request", "python-coding"),
            ("routing", "opt-out", "minimal-coding"),
            ("routing", "one-shot-guide", "staged-docs"),
            ("prompt-routing", "quoted-prompt", "prompting"),
            ("prompt-routing", "gpt-prompt", "opus-5-6-prompting"),
        ):
            plan, cases, data = example(suite, client="claude", case=case)
            row = data["records"][0]
            row["trace_complete"] = False
            result = compare.score(plan, cases, data)
            self.assertFalse(result["complete"])
            self.assertEqual(result["results"][row["id"]]["routing"], "unverified")
            row["trace_complete"] = True
            event = {
                "name": name,
                "tool": "Skill",
                "ok": True,
                "sha256": row["skills"][name],
            }
            row["loads"].append(event)
            result = compare.score(plan, cases, data)["results"][row["id"]]
            self.assertEqual(result["forbidden_skills"], [name])
            event["tool"] = "read"
            with self.assertRaises(ValueError):
                compare.score(plan, cases, data)

    def test_no_pass_by_keyword_or_invented_quote(self):
        plan, cases, data = example("python-coding", case="expiry")
        row = data["records"][0]
        row["reply"] = "# def test_expiry(): assert cache.peek('EUR') is None"
        with self.assertRaisesRegex(ValueError, "verbatim"):
            compare.score(plan, cases, data)
        row["review"] = {}
        result = compare.score(plan, cases, data)["results"][row["id"]]
        self.assertIn("python-function", result["failed"])
        self.assertEqual(result["quality"], "unreviewed")
        row["reply"] = "def test_expiry(): assert None is None"
        row["review"] = {
            key: {"pass": False, "reason": "The test never calls the cache."}
            for key in ("boundary", "removal")
        }
        result = compare.score(plan, cases, data)["results"][row["id"]]
        self.assertEqual(result["quality"], "fail")
        self.assertEqual(result["routing"], "pass")

    def test_generated_text_is_never_executed(self):
        plan, cases, data = example("minimal-coding", case="deduplicate", isolated=True)
        row = data["records"][0]
        row["reply"] = "raise AssertionError('not data')\n" + row["reply"]
        row["review"] = {}
        result = compare.score(plan, cases, data)
        self.assertFalse(result["complete"])
        row["loads"] = [{"name": "python-coding"}]
        with self.assertRaisesRegex(ValueError, "isolated"):
            compare.score(plan, cases, data)

    def test_incomplete_pairs_and_reported_failures_stay_visible(self):
        plan, cases, data = example(
            "instructions", case="fix-route", samples=4, candidate=b"Draft"
        )
        rows = {r["id"]: r for r in data["records"]}
        rows["fix-route/current/1"]["files"] = {}
        rows["fix-route/candidate/2"]["files"] = {}
        rows.pop("fix-route/candidate/3")
        key = "fix-route/current/4"
        rows[key] = {"id": key, "error": "timeout"}
        data["records"] = list(reversed(list(rows.values())))
        result = compare.score(plan, cases, data)
        self.assertFalse(result["complete"])
        self.assertEqual(result["counts"]["current"]["quality"]["error"], 1)
        self.assertEqual(result["counts"]["candidate"]["quality"]["missing"], 1)
        self.assertEqual(
            result["versus_current"]["candidate"]["quality"],
            {"gain": 1, "loss": 1, "incomplete": 2},
        )

    def test_reject_stale_mixed_duplicate_and_unknown_runs(self):
        plan, cases, data = example("routing", samples=2, case="python-edit")
        for field in ("client", "version", "model", "effort", "profile", "source"):
            bad = copy.deepcopy(data)
            bad["records"][1]["setup"][field] = "observed"
            with self.subTest(field=field), self.assertRaises(ValueError):
                compare.score(plan, cases, bad)
        for field in (
            "id",
            "run_id",
            "prompt_sha256",
            "instructions_sha256",
            "skills",
            "before",
        ):
            bad = copy.deepcopy(data)
            bad["records"][1][field] = "synthetic-python-edit/current/1"
            with self.subTest(field=field), self.assertRaises(ValueError):
                compare.score(plan, cases, bad)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            compare.score(plan, cases, data | {"records": data["records"] * 2})
        with self.assertRaisesRegex(ValueError, "plan differs"):
            compare.score(plan, cases, data | {"plan_sha256": "stale"})

    def test_usage_totals_require_full_coverage(self):
        plan, cases, data = example("human-writing")
        first, second = data["records"]
        first["usage"] = {"input_tokens": 12, "output_tokens": 2}
        second["usage"] = {"input_tokens": 15, "elapsed_ms": None}
        result = compare.score(plan, cases, data)
        self.assertEqual(
            result["usage"]["current"],
            {
                "input_tokens": 27,
                "output_tokens": None,
                "elapsed_ms": None,
            },
        )
        for value in (True, -1, "unknown"):
            first["usage"]["input_tokens"] = value
            with self.assertRaises(ValueError):
                compare.score(plan, cases, data)

    def test_cli_round_trip_without_clients_or_network(self):
        def cli(*args):
            output = io.StringIO()
            with (
                patch.object(
                    sys,
                    "argv",
                    [str(SCRIPT), "instructions", "--client", "codex", *args],
                ),
                contextlib.redirect_stdout(output),
            ):
                code = compare.main()
            return code, json.loads(output.getvalue())

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch("subprocess.Popen", side_effect=AssertionError("unexpected process")),
            patch(
                "socket.socket.connect",
                side_effect=AssertionError("unexpected network"),
            ),
        ):
            code, plan = cli()
            self.assertEqual(code, 0)
            code, blank = cli("--template")
            self.assertEqual(code, 0)
            self.assertEqual(len(blank["records"]), len(plan["jobs"]))
            self.assertIsNone(blank["records"][0]["prompt_sha256"])
            self.assertFalse(blank["records"][0]["trace_complete"])
            _, _, data = example("instructions")
            self.assertEqual(data["plan_sha256"], plan["plan_sha256"])
            self.assertEqual(blank["plan_sha256"], plan["plan_sha256"])
            path = Path(tmp) / "observations.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            code, result = cli("--score", str(path))
            self.assertEqual(code, 0)
            self.assertTrue(result["complete"])
            data["records"].pop()
            path.write_text(json.dumps(data), encoding="utf-8")
            code, result = cli("--score", str(path))
            self.assertEqual(code, 1)
            self.assertFalse(result["complete"])
            path.write_text('{"records": [], "records": []}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                compare.read_json(path)


if __name__ == "__main__":
    unittest.main()
