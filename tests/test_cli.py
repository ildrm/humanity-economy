from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
LAUNCHER = PROJECT_ROOT / "human_economic_dashboard.py"


class CliTests(unittest.TestCase):
    def run_cli(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(LAUNCHER), *args],
            cwd=PROJECT_ROOT,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            timeout=60,
            check=False,
        )

    def test_list_and_explain_commands(self) -> None:
        countries = self.run_cli("--list-countries")
        concepts = self.run_cli("--list-concepts")
        explain = self.run_cli("--explain", "economic_justice")
        self.assertEqual(countries.returncode, 0, countries.stderr)
        self.assertIn("United States", countries.stdout)
        self.assertEqual(concepts.returncode, 0, concepts.stderr)
        self.assertIn("NORMATIVE_PROXY", concepts.stdout)
        self.assertIn("not an objective", explain.stdout)

    def test_offline_json_and_html_commands(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            json_path = Path(directory) / "report.json"
            html_path = Path(directory) / "report.html"
            result = self.run_cli(
                "--no-web",
                "--countries",
                "us,jp,de",
                "--concepts",
                "inflation,stagflation_risk,economic_justice,famine_risk",
                "--sensitivity-iterations",
                "60",
                "--output",
                str(json_path),
                "--html",
                str(html_path),
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            payload = json.loads(json_path.read_text(encoding="utf-8"))
            self.assertEqual(len(payload["countries"]), 3)
            self.assertIn("<!doctype html>", html_path.read_text(encoding="utf-8"))

    def test_as_of_and_central_bank_only_commands(self) -> None:
        result = self.run_cli(
            "--no-web",
            "--countries",
            "us",
            "--concepts",
            "inflation,economic_growth,economic_justice",
            "--central-bank-only",
            "--as-of",
            "2026-08-25",
            "--sensitivity-iterations",
            "60",
            "--json",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertTrue(payload["mode"]["central_bank_only"])
        self.assertEqual(
            payload["countries"][0]["concepts"]["inflation"]["evidence_status"],
            "INSUFFICIENT_EVIDENCE",
        )

    def test_invalid_manual_json_fails_loudly(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.json"
            path.write_text('{"headline_inflation_yoy": NaN}', encoding="utf-8")
            result = self.run_cli("--no-web", "--countries", "us", "--input-json", str(path))
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Non-finite", result.stderr)


if __name__ == "__main__":
    unittest.main()
