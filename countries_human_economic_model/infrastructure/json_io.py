"""Strict JSON input and atomic UTF-8 output boundaries."""

from __future__ import annotations

import json
import math
import os
import tempfile
from pathlib import Path
from typing import Any


def _reject_constant(*, value: str) -> None:
    raise ValueError(f"Non-finite JSON number is not allowed: {value}")


def load_json_object(*, path: str | None) -> dict[str, Any]:
    if path is None:
        return {}
    source = Path(path)
    if not source.is_file():
        raise ValueError(f"JSON input does not exist or is not a file: {path}")
    with source.open("r", encoding="utf-8") as handle:
        payload = json.load(handle, parse_constant=lambda value: _reject_constant(value=value))
    if not isinstance(payload, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return payload


def _validate_finite(*, value: Any, location: str = "root") -> None:
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError(f"Non-finite output value at {location}")
    if isinstance(value, dict):
        for key, item in value.items():
            _validate_finite(value=item, location=f"{location}.{key}")
    elif isinstance(value, (list, tuple)):
        for index, item in enumerate(value):
            _validate_finite(value=item, location=f"{location}[{index}]")


def write_text(*, path: str, text: str) -> None:
    target = Path(path).resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary_name = ""
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", delete=False, dir=target.parent, suffix=".tmp"
        ) as handle:
            temporary_name = handle.name
            handle.write(text)
        os.replace(temporary_name, target)
    except Exception:
        try:
            if temporary_name:
                Path(temporary_name).unlink(missing_ok=True)
        finally:
            raise


def write_json(*, path: str, value: dict[str, Any]) -> None:
    _validate_finite(value=value)
    write_text(path=path, text=json.dumps(value, ensure_ascii=False, indent=2) + "\n")
