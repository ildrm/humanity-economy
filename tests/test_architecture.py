from __future__ import annotations

import ast
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PACKAGE_ROOT = PROJECT_ROOT / "countries_human_economic_model"


class ArchitectureTests(unittest.TestCase):
    def test_dependency_direction(self) -> None:
        forbidden = {
            "domain": ("application", "infrastructure", "countries", "sources", "presentation"),
            "application": ("infrastructure", "countries", "sources", "presentation"),
            "infrastructure": ("application", "countries", "sources", "presentation"),
        }
        for layer, forbidden_layers in forbidden.items():
            for path in (PACKAGE_ROOT / layer).glob("*.py"):
                tree = ast.parse(path.read_text(encoding="utf-8"))
                names = [
                    node.module or "" for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)
                ]
                names.extend(
                    alias.name
                    for node in ast.walk(tree)
                    if isinstance(node, ast.Import)
                    for alias in node.names
                )
                for forbidden_layer in forbidden_layers:
                    prefix = f"countries_human_economic_model.{forbidden_layer}"
                    self.assertFalse(
                        any(name.startswith(prefix) for name in names),
                        f"{path} imports {forbidden_layer}",
                    )

    def test_country_and_source_layers_do_not_import_presentation(self) -> None:
        for layer in ("countries", "sources"):
            for path in (PACKAGE_ROOT / layer).glob("*.py"):
                self.assertNotIn(".presentation", path.read_text(encoding="utf-8"))

    def test_one_thin_root_launcher(self) -> None:
        launchers = list(PROJECT_ROOT.glob("*_dashboard.py"))
        self.assertEqual([path.name for path in launchers], ["human_economic_dashboard.py"])
        self.assertLessEqual(len(launchers[0].read_text(encoding="utf-8").splitlines()), 8)

    def test_package_initializers_are_empty(self) -> None:
        for path in PACKAGE_ROOT.rglob("__init__.py"):
            self.assertEqual(path.read_text(encoding="utf-8"), "", path)

    def test_no_mandatory_placeholders(self) -> None:
        forbidden = ("TODO", "implement later", "left as exercise", "placeholder implementation")
        for path in PACKAGE_ROOT.rglob("*.py"):
            text = path.read_text(encoding="utf-8")
            for phrase in forbidden:
                self.assertNotIn(phrase, text, path)


if __name__ == "__main__":
    unittest.main()
