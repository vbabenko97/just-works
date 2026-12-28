"""Render the published prompt examples with synthetic data. No model calls."""

import json
import re
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[2] / ".claude/skills/prompting"


class PromptTemplateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        try:
            from jinja2 import Environment, StrictUndefined
        except ModuleNotFoundError as exc:
            if exc.name != "jinja2":
                raise
            raise unittest.SkipTest(
                "Install Jinja2 to render the prompt examples"
            ) from exc

        reference = (SKILL / "references/jinja-patterns.md").read_text(encoding="utf-8")
        environment = Environment(undefined=StrictUndefined)
        cls.templates = [
            environment.from_string(source)
            for source in re.findall(
                r"^```jinja\n(.*?)^```$", reference, re.MULTILINE | re.DOTALL
            )
        ]

    def test_classifier_preserves_overrides_and_literal_input(self) -> None:
        classifier, _, _ = self.templates
        inputs = {"labels": ["yes", "no"], "message": "{{ untouched }}"}
        default = classifier.render(**inputs)
        self.assertIn("English", default)
        self.assertIn("{{ untouched }}", default)
        custom = classifier.render(
            **inputs, language="French", examples=[{"text": "OK", "answer": "yes"}]
        )
        self.assertIn("French", custom)
        self.assertNotIn("English", custom)
        self.assertIn('"OK"', custom)

    def test_json_keys_survive_rendering(self) -> None:
        _, extraction, _ = self.templates
        for fields in ([], ["total"], ['a"b', "c\\d", "line\nbreak", "{{ literal }}"]):
            with self.subTest(fields=fields):
                rendered = extraction.render(fields=fields, input_text="receipt")
                example = json.loads(rendered[rendered.index("{") :])
                self.assertEqual(list(example), fields)

    def test_document_numbers_identify_the_supplied_sources(self) -> None:
        _, _, synthesis = self.templates
        rendered = synthesis.render(documents=["alpha", "beta"], question="Which?")
        self.assertIn('Document 1: "alpha"', rendered)
        self.assertIn('Document 2: "beta"', rendered)
        self.assertIn("Which?", rendered)


if __name__ == "__main__":
    unittest.main()
