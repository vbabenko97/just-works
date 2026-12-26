"""Synthetic checks for financial inputs and demo recording credentials."""

from __future__ import annotations

import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]


def load_module(name: str, relative_path: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative_path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


AUDITOR = load_module(
    "audit_finances",
    ".claude/skills/cashflow-and-net-worth-auditor/scripts/audit_finances.py",
)
PRIORITIZER = load_module(
    "prioritize_debts",
    ".claude/skills/debt-and-obligation-prioritizer/scripts/prioritize_debts.py",
)
SCENARIO = load_module("demo_scenario", ".claude/skills/demo-video/scenario.py")


class CashflowAuditTests(unittest.TestCase):
    def test_pending_amount_stops_the_report_before_output(self) -> None:
        data = {
            "transactions": [
                {
                    "type": "expense",
                    "amount": "[NEEDS_REVIEW]",
                    "description": "private-note",
                },
                {"type": "income", "amount": 45.00},
            ]
        }
        with tempfile.TemporaryDirectory() as folder:
            src = Path(folder) / "transactions.json"
            target = Path(folder) / "report.md"
            src.write_text(json.dumps(data), encoding="utf-8")
            target.write_text("unchanged", encoding="utf-8")
            argv = ["audit", str(src), "--output", str(target)]
            with (
                patch.object(sys, "argv", argv),
                patch.object(sys, "stdout", io.StringIO()) as out,
                patch.object(sys, "stderr", io.StringIO()) as err,
            ):
                self.assertEqual(3, AUDITOR.main())
            self.assertEqual("", out.getvalue())
            self.assertIn("[NEEDS_REVIEW]", err.getvalue())
            self.assertNotIn("private-note", err.getvalue())
            self.assertEqual("unchanged", target.read_text(encoding="utf-8"))

    def test_unresolved_numbers_cannot_fall_back_to_zero(self) -> None:
        for record in (
            {"accounts": [{"closing_balance": "[NEEDS_REVIEW] EUR"}]},
            {"assets": [{"opening_value": "[NEEDS_REVIEW]"}]},
            {"liabilities": [{"apr": "[NEEDS_REVIEW]"}]},
            {"liquid_emergency_assets": {"USD": "[NEEDS_REVIEW]"}},
            {"liquid_emergency_assets": "[NEEDS_REVIEW]"},
        ):
            with (
                self.subTest(record=record),
                self.assertRaisesRegex(AUDITOR.UnresolvedValue, "NEEDS_REVIEW"),
            ):
                AUDITOR.build_report(record)

    def test_confirmed_zero_and_amount_beside_pending_note_still_count(self) -> None:
        data = {
            "transactions": [
                {"type": "expense", "amount": 0, "currency": "EUR"},
                {
                    "type": "income",
                    "amount": 11.25,
                    "description": "[NEEDS_REVIEW]",
                    "currency": "EUR",
                },
            ]
        }
        totals = AUDITOR.summarize_transactions(data)
        self.assertEqual({"EUR": 0.0}, totals["total_expenses"])
        self.assertEqual({"EUR": 11.25}, totals["total_income"])
        self.assertEqual(9.0, AUDITOR.as_float(None, 9.0))


class SensitiveInputTests(unittest.TestCase):
    def test_apr_formats_have_one_meaning(self) -> None:
        for value in ("24.9", "24,9", "24.9%", "0.249", "24,9 %", 24.9, 0.249):
            self.assertEqual(0.249, PRIORITIZER.parse_apr(value))
            ranked = PRIORITIZER.rank_item({"balance": 500, "interest_rate": value})
            self.assertEqual(0.249, ranked.effective_annual_cost)
        self.assertEqual(0.01, PRIORITIZER.parse_apr("1%"))
        self.assertEqual(1.0, PRIORITIZER.parse_apr(1))

    def test_leading_decimal_apr(self) -> None:
        for value in (".5%", ",5 %"):
            self.assertEqual(0.005, PRIORITIZER.parse_apr(value))
        for value in (".249", ",249"):
            self.assertEqual(0.249, PRIORITIZER.parse_apr(value))

    def test_small_json_apr_matches_decimal_text(self) -> None:
        for value in json.loads('[0.00001, 1e-5, "0.00001", "0.001%"]'):
            with self.subTest(value=value):
                row = {"balance": 500, "apr": value}
                self.assertEqual(0.00001, PRIORITIZER.rank_item(row).apr)

    def test_missing_and_zero_apr_are_distinct(self) -> None:
        unknown = PRIORITIZER.rank_item({"balance": 500})
        zero = PRIORITIZER.rank_item({"balance": 500, "apr": 0})
        self.assertIn("APR unknown", " ".join(unknown.risk_flags))
        self.assertNotIn("APR unknown", " ".join(zero.risk_flags))

    def test_invalid_apr_is_not_zeroed(self) -> None:
        for value in (
            "unknown",
            "-1",
            True,
            "NaN",
            "9" * 400,
            "1,2.3",
            ".%",
            ",",
            -0.5,
            float("inf"),
            float("nan"),
            10**400,
            "1e-5",
        ):
            with self.subTest(value=value), self.assertRaises((TypeError, ValueError)):
                PRIORITIZER.parse_apr(value)

    def test_invalid_rate_reports_only_record_field_and_reason(self) -> None:
        private = "synthetic-private-cell"
        with self.assertRaises(ValueError) as error:
            PRIORITIZER.parse_apr(private)
        self.assertNotIn(private, str(error.exception))

        for name, field, content in (
            ("debts.csv", "apr", f"balance,apr\n500,0.12\n300,{private}\n"),
            (
                "debts.json",
                "interest_rate",
                json.dumps([{"apr": 0.12}, {"interest_rate": private}]),
            ),
        ):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as folder:
                src = Path(folder) / name
                src.write_text(content, encoding="utf-8")
                with (
                    patch.object(sys, "argv", ["prioritize", str(src)]),
                    patch.object(sys, "stdout", io.StringIO()) as out,
                    patch.object(sys, "stderr", io.StringIO()) as err,
                    self.assertRaises(SystemExit) as exit_code,
                ):
                    PRIORITIZER.main()
                self.assertEqual(2, exit_code.exception.code)
                self.assertEqual("", out.getvalue())
                self.assertIn(f"Record 2, field {field}", err.getvalue())
                self.assertIn("nonnegative", err.getvalue())
                self.assertNotIn(private, err.getvalue())
                self.assertNotIn("Traceback", err.getvalue())

    def test_scenario_keeps_secret_reference_and_plain_text(self) -> None:
        with patch.dict(
            os.environ, {"DEMO_USER": "canary-user", "DEMO_PASS": "canary-pass"}
        ):
            scenario = SCENARIO.parse(
                'url: https://example.test\n\n> fill "Email" with "$DEMO_USER"\n'
                '> type "plain text" into "Message"\n> type "${DEMO_PASS}" into "Password"\n'
            )

        self.assertEqual("$DEMO_USER", scenario["steps"][0]["actions"][0]["text"])
        self.assertEqual("plain text", scenario["steps"][0]["actions"][1]["text"])
        self.assertEqual("${DEMO_PASS}", scenario["steps"][0]["actions"][2]["text"])
        self.assertNotIn("canary-", json.dumps(scenario))
        actions = scenario["steps"][0]["actions"]
        self.assertIs(actions[0]["expandEnv"], True)
        self.assertNotIn("expandEnv", actions[1])
        self.assertIs(actions[2]["expandEnv"], True)

    def test_json_input_is_literal_unless_explicitly_marked(self) -> None:
        script = """
        const assert = require('node:assert/strict');
        const inputText = require('./input-text.cjs');
        const env = {DEMO_USER: 'canary-user', DEMO_PASS: 'canary-pass'};
        for (const type of ['type', 'fill']) {
            const action = {type, text: '$DEMO_USER/${DEMO_PASS}'};
            assert.equal(inputText(action, env), action.text);
            assert.equal(inputText({...action, expandEnv: 'true'}, env), action.text);
            assert.equal(inputText({...action, expandEnv: true}, env), 'canary-user/canary-pass');
            assert.equal(inputText(action, {}), action.text);
            assert.throws(() => inputText({...action, expandEnv: true}, {}), /DEMO_USER/);
        }
        """
        subprocess.run(
            ["node", "-e", script],
            cwd=ROOT / ".claude/skills/demo-video",
            env={"PATH": os.environ["PATH"]},
            check=True,
        )


if __name__ == "__main__":
    unittest.main()
