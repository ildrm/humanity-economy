from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from countries_human_economic_model.infrastructure.cache import FileCache
from countries_human_economic_model.infrastructure.json_io import load_json_object
from countries_human_economic_model.infrastructure.parsing import (
    csv_rows,
    finite_number,
    latest_world_bank_values,
    world_bank_series_values,
)

FIXTURES = Path(__file__).resolve().parent / "fixtures"


class ParserFixtureTests(unittest.TestCase):
    def test_world_bank_fixture_skips_null_and_bad_values(self) -> None:
        payload = json.loads((FIXTURES / "world_bank.json").read_text(encoding="utf-8"))
        self.assertEqual(latest_world_bank_values(payload=payload), [("2024", 2.75), ("2023", 3.1)])
        self.assertEqual(
            world_bank_series_values(payload=payload),
            {"FP.CPI.TOTL.ZG": [("2024", 2.75), ("2023", 3.1)]},
        )

    def test_world_bank_no_data_response_is_empty_not_malformed(self) -> None:
        payload = [{"page": 0, "total": 0}, None]
        self.assertEqual(world_bank_series_values(payload=payload), {})

    def test_csv_fixtures_are_bounded_and_parseable(self) -> None:
        ecb = csv_rows(text=(FIXTURES / "ecb_policy.csv").read_text(encoding="utf-8"))
        fred = csv_rows(text=(FIXTURES / "fred.csv").read_text(encoding="utf-8"))
        self.assertEqual(ecb[-1]["OBS_VALUE"], "2.25")
        self.assertEqual(fred[0]["CPIAUCSL"], "320.0")
        with self.assertRaises(ValueError):
            csv_rows(text="a\n1\n2\n", maximum_rows=1)

    def test_malformed_numeric_values_fail(self) -> None:
        with self.assertRaises(ValueError):
            finite_number(raw=True, field_name="value")
        with self.assertRaises(ValueError):
            latest_world_bank_values(payload={"bad": "shape"})

    def test_strict_json_rejects_non_finite_and_array_root(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            invalid = Path(directory) / "invalid.json"
            invalid.write_text('{"x": NaN}', encoding="utf-8")
            with self.assertRaises(ValueError):
                load_json_object(path=str(invalid))
            invalid.write_text("[]", encoding="utf-8")
            with self.assertRaises(ValueError):
                load_json_object(path=str(invalid))


class CacheTests(unittest.TestCase):
    def test_round_trip_and_expiration_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            cache = FileCache(directory=directory, maximum_entry_bytes=1_000)
            url = "https://api.worldbank.org/test"
            entry = cache.put(
                url=url,
                text="{}",
                status_code=200,
                headers={"ETag": "abc"},
                ttl_seconds=60,
            )
            loaded = cache.get(url=url, allow_expired=False)
            self.assertIsNotNone(loaded)
            self.assertEqual(loaded.text, "{}")
            self.assertEqual(loaded.key, entry.key)

    def test_cache_key_cannot_traverse(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            cache = FileCache(directory=directory, maximum_entry_bytes=100)
            with self.assertRaises(ValueError):
                cache._path(key="../escape")

    def test_oversized_cache_entry_fails(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            cache = FileCache(directory=directory, maximum_entry_bytes=4)
            with self.assertRaises(ValueError):
                cache.put(
                    url="https://api.worldbank.org/test",
                    text="12345",
                    status_code=200,
                    headers={},
                    ttl_seconds=1,
                )


if __name__ == "__main__":
    unittest.main()
