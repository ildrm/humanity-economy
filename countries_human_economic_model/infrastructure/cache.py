"""Bounded deterministic filesystem cache with metadata and atomic writes."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True, slots=True)
class CacheEntry:
    key: str
    url: str
    text: str
    fetched_at: str
    expires_at: str
    status_code: int
    headers: dict[str, str]

    @property
    def expired(self) -> bool:
        return dt.datetime.now(dt.UTC) >= dt.datetime.fromisoformat(self.expires_at)


class FileCache:
    def __init__(self, *, directory: str, maximum_entry_bytes: int) -> None:
        self.root = Path(directory).resolve()
        self.maximum_entry_bytes = maximum_entry_bytes
        self.root.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def key_for(*, url: str) -> str:
        return hashlib.sha256(url.encode("utf-8")).hexdigest()

    def _path(self, *, key: str) -> Path:
        if not key or any(character not in "0123456789abcdef" for character in key):
            raise ValueError("Invalid cache key")
        candidate = (self.root / f"{key}.json").resolve()
        if candidate.parent != self.root:
            raise ValueError("Cache path escaped its configured root")
        return candidate

    def get(self, *, url: str, allow_expired: bool) -> CacheEntry | None:
        path = self._path(key=self.key_for(url=url))
        if not path.exists() or path.stat().st_size > self.maximum_entry_bytes * 2:
            return None
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            entry = CacheEntry(
                key=str(payload["key"]),
                url=str(payload["url"]),
                text=str(payload["text"]),
                fetched_at=str(payload["fetched_at"]),
                expires_at=str(payload["expires_at"]),
                status_code=int(payload["status_code"]),
                headers={str(key).lower(): str(value) for key, value in payload["headers"].items()},
            )
        except (KeyError, TypeError, ValueError, json.JSONDecodeError, OSError):
            return None
        if entry.key != self.key_for(url=url) or entry.url != url:
            return None
        return entry if allow_expired or not entry.expired else None

    def put(
        self,
        *,
        url: str,
        text: str,
        status_code: int,
        headers: dict[str, str],
        ttl_seconds: int,
    ) -> CacheEntry:
        encoded = text.encode("utf-8")
        if len(encoded) > self.maximum_entry_bytes:
            raise ValueError("Cache entry exceeds configured size limit")
        now = dt.datetime.now(dt.UTC)
        entry = CacheEntry(
            key=self.key_for(url=url),
            url=url,
            text=text,
            fetched_at=now.isoformat(),
            expires_at=(now + dt.timedelta(seconds=ttl_seconds)).isoformat(),
            status_code=status_code,
            headers={str(key).lower(): str(value) for key, value in headers.items()},
        )
        payload: dict[str, Any] = {
            "key": entry.key,
            "url": entry.url,
            "text": entry.text,
            "fetched_at": entry.fetched_at,
            "expires_at": entry.expires_at,
            "status_code": entry.status_code,
            "headers": entry.headers,
        }
        path = self._path(key=entry.key)
        temporary_name = ""
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", delete=False, dir=self.root, suffix=".tmp"
            ) as handle:
                temporary_name = handle.name
                json.dump(payload, handle, ensure_ascii=False, separators=(",", ":"))
            os.replace(temporary_name, path)
        except Exception:
            try:
                if temporary_name:
                    Path(temporary_name).unlink(missing_ok=True)
            finally:
                raise
        return entry
