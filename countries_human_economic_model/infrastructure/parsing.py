"""Strict small parsers used by official source adapters."""

from __future__ import annotations

import csv
import io
import math
from typing import Any


def finite_number(*, raw: Any, field_name: str) -> float:
    if isinstance(raw, bool):
        raise ValueError(f"{field_name} cannot be Boolean")
    try:
        value = float(raw)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field_name} is not numeric: {raw!r}") from exc
    if not math.isfinite(value):
        raise ValueError(f"{field_name} must be finite")
    return value


def csv_rows(*, text: str, maximum_rows: int = 100_000) -> list[dict[str, str]]:
    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames is None:
        raise ValueError("CSV response has no header")
    rows: list[dict[str, str]] = []
    for index, row in enumerate(reader):
        if index >= maximum_rows:
            raise ValueError("CSV response exceeded the row limit")
        rows.append({str(key): str(value or "") for key, value in row.items() if key is not None})
    return rows


def world_bank_series_values(*, payload: Any) -> dict[str, list[tuple[str, float]]]:
    if not isinstance(payload, list) or len(payload) < 2:
        raise ValueError("Malformed World Bank response")
    if payload[1] is None:
        return {}
    if not isinstance(payload[1], list):
        raise ValueError("Malformed World Bank response")
    result: dict[str, list[tuple[str, float]]] = {}
    for item in payload[1]:
        if not isinstance(item, dict) or item.get("value") is None:
            continue
        try:
            indicator = item.get("indicator", {})
            indicator_id = str(indicator.get("id", "")) if isinstance(indicator, dict) else ""
            result.setdefault(indicator_id, []).append(
                (str(item["date"]), finite_number(raw=item["value"], field_name="value"))
            )
        except (KeyError, ValueError):
            continue
    return result


def latest_world_bank_values(*, payload: Any) -> list[tuple[str, float]]:
    grouped = world_bank_series_values(payload=payload)
    return [item for values in grouped.values() for item in values]
