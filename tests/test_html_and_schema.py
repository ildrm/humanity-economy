from __future__ import annotations

import datetime as dt
import json
import unittest
from pathlib import Path

from bs4 import BeautifulSoup
from jsonschema import Draft202012Validator, FormatChecker

from countries_human_economic_model.application.provider import FetchOptions
from countries_human_economic_model.application.suite_service import build_suite
from countries_human_economic_model.countries.registry import PROVIDERS
from countries_human_economic_model.presentation.html_report import render_html

PROJECT_ROOT = Path(__file__).resolve().parents[1]


class HtmlAndSchemaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.concepts = (
            "inflation",
            "inflation_pressure",
            "stagflation_risk",
            "economic_pressure",
            "economic_justice",
            "economic_oppression_risk",
            "famine_risk",
        )
        cls.suite = build_suite(
            providers=[PROVIDERS["us"], PROVIDERS["jp"], PROVIDERS["de"]],
            options=FetchOptions(
                as_of=dt.date(2026, 8, 25),
                central_bank_only=False,
                offline=True,
                debug=False,
                timeout_seconds=1.0,
                retry_count=0,
                cache_dir=".cache/test-html",
                refresh_cache=False,
                use_seed=True,
                history_start=None,
            ),
            manual_payload={},
            selected_concepts=cls.concepts,
            random_seed=7,
            sensitivity_iterations=60,
            minimum_ranking_confidence=0.4,
        )

    def test_report_matches_json_schema(self) -> None:
        schema = json.loads(
            (PROJECT_ROOT / "schemas" / "report.schema.json").read_text(encoding="utf-8")
        )
        errors = sorted(
            Draft202012Validator(schema, format_checker=FormatChecker()).iter_errors(self.suite),
            key=lambda item: list(item.path),
        )
        self.assertFalse(errors, "\n".join(error.message for error in errors))

    def test_html_is_self_contained_responsive_and_accessible(self) -> None:
        document = render_html(suite=self.suite, selected_concepts=self.concepts)
        page = BeautifulSoup(document, "html.parser")
        self.assertIsNotNone(page.find("script", {"type": "application/json", "id": "reportData"}))
        self.assertFalse(page.find("link", rel="stylesheet"))
        self.assertFalse(page.find("script", src=True))
        self.assertEqual(len(page.select(".country-section")), 3)
        self.assertIsNotNone(page.select_one("#countryFilter"))
        self.assertIsNotNone(page.select_one(".heatmap"))
        self.assertIsNotNone(page.select_one(".relationship-graph"))
        self.assertIsNotNone(page.select_one(".sensitivity"))
        self.assertIn("@media(max-width:420px)", document)
        self.assertIn("@media print", document)
        self.assertIn("size:A4 landscape", document)
        self.assertIn("print-color-adjust:exact", document)
        self.assertIn("beforeprint", document)
        self.assertIsNotNone(page.select_one(".evidence-appendix .print-only"))
        self.assertIn("aria-label", document)

    def test_historical_scores_render_as_inline_svg(self) -> None:
        report = self.suite["countries"][0]
        original = report["historical"]
        report["historical"] = {
            "economic_pressure": [
                {"as_of": "2026-01-01", "score": 42.0},
                {"as_of": "2026-08-01", "score": 55.0},
            ]
        }
        try:
            document = render_html(suite=self.suite, selected_concepts=self.concepts)
        finally:
            report["historical"] = original
        page = BeautifulSoup(document, "html.parser")
        self.assertIsNotNone(page.select_one("figure.trend svg polyline"))

    def test_untrusted_visible_text_and_script_end_are_escaped(self) -> None:
        report = self.suite["countries"][0]
        original = report["metadata"]["name"]
        report["metadata"]["name"] = "</script><script>alert(1)</script>"
        try:
            document = render_html(suite=self.suite, selected_concepts=self.concepts)
        finally:
            report["metadata"]["name"] = original
        self.assertIn("&lt;/script&gt;&lt;script&gt;alert(1)&lt;/script&gt;", document)
        embedded = (
            BeautifulSoup(document, "html.parser").find("script", {"id": "reportData"}).string
        )
        self.assertNotIn("</script>", embedded.lower())

    def test_template_tokens_are_fully_replaced(self) -> None:
        document = render_html(suite=self.suite, selected_concepts=self.concepts)
        self.assertNotRegex(document, r"__[A-Z0-9_]+__")


if __name__ == "__main__":
    unittest.main()
