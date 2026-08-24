"""Shared hardened HTTP client for configured official public sources."""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlencode, urlparse

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from countries_human_economic_model.infrastructure.cache import FileCache

USER_AGENT = (
    "countries-human-economic-model/1.0 (+https://github.com/ildrm/countries-human-economic-model)"
)
MAX_RESPONSE_BYTES = 10_000_000
ALLOWED_HOST_SUFFIXES = (
    "api.worldbank.org",
    "fred.stlouisfed.org",
    "data-api.ecb.europa.eu",
    "bankofcanada.ca",
    "api.bcb.gov.br",
)


@dataclass(frozen=True, slots=True)
class HttpResult:
    url: str
    text: str
    status_code: int
    headers: dict[str, str]
    retrieved_at: str
    cache_used: bool
    stale_cache: bool

    def json(self) -> Any:
        return json.loads(self.text)


class HttpClient:
    def __init__(
        self,
        *,
        debug: bool,
        timeout_seconds: float,
        retry_count: int,
        cache_dir: str,
        refresh_cache: bool,
        offline: bool,
        cache_ttl_seconds: int = 86_400,
    ) -> None:
        if timeout_seconds <= 0.0:
            raise ValueError("HTTP timeout must be positive")
        self.debug = debug
        self.timeout_seconds = timeout_seconds
        self.refresh_cache = refresh_cache
        self.offline = offline
        self.cache_ttl_seconds = cache_ttl_seconds
        self.cache = FileCache(directory=cache_dir, maximum_entry_bytes=MAX_RESPONSE_BYTES)
        self.session = requests.Session()
        self.session.headers.update(
            {"User-Agent": USER_AGENT, "Accept": "application/json,text/csv;q=0.9,*/*;q=0.2"}
        )
        retries = Retry(
            total=retry_count,
            connect=retry_count,
            read=retry_count,
            backoff_factor=0.5,
            status_forcelist=(429, 500, 502, 503, 504),
            allowed_methods=frozenset({"GET"}),
            respect_retry_after_header=True,
        )
        adapter = HTTPAdapter(max_retries=retries)
        self.session.mount("https://", adapter)

    @staticmethod
    def _validate_url(*, url: str) -> None:
        parsed = urlparse(url)
        host = (parsed.hostname or "").lower()
        if parsed.scheme != "https" or not any(
            host == suffix or host.endswith(f".{suffix}") for suffix in ALLOWED_HOST_SUFFIXES
        ):
            raise ValueError(f"Unapproved official-source URL: {url}")

    def get(
        self,
        *,
        url: str,
        params: dict[str, str | int] | None = None,
        accept: str | None = None,
    ) -> HttpResult:
        query = urlencode(sorted((params or {}).items()))
        final_url = f"{url}?{query}" if query else url
        self._validate_url(url=final_url)
        cached = self.cache.get(url=final_url, allow_expired=self.offline)
        if self.offline:
            if cached is None:
                raise ConnectionError(f"No cached response is available for {url}")
            return HttpResult(
                url=final_url,
                text=cached.text,
                status_code=cached.status_code,
                headers=cached.headers,
                retrieved_at=cached.fetched_at,
                cache_used=True,
                stale_cache=cached.expired,
            )
        if cached is not None and not self.refresh_cache and not cached.expired:
            return HttpResult(
                url=final_url,
                text=cached.text,
                status_code=cached.status_code,
                headers=cached.headers,
                retrieved_at=cached.fetched_at,
                cache_used=True,
                stale_cache=False,
            )
        headers = {"Accept": accept} if accept else {}
        expired = self.cache.get(url=final_url, allow_expired=True)
        if expired is not None:
            if expired.headers.get("etag"):
                headers["If-None-Match"] = expired.headers["etag"]
            if expired.headers.get("last-modified"):
                headers["If-Modified-Since"] = expired.headers["last-modified"]
        if self.debug:
            print(f"[debug] GET {final_url}", file=sys.stderr)
        response = self.session.get(
            url,
            params=params,
            headers=headers,
            timeout=(min(10.0, self.timeout_seconds), self.timeout_seconds),
            allow_redirects=True,
            stream=True,
        )
        self._validate_url(url=str(getattr(response, "url", url)))
        if response.status_code == 304 and expired is not None:
            return HttpResult(
                url=final_url,
                text=expired.text,
                status_code=200,
                headers=expired.headers,
                retrieved_at=expired.fetched_at,
                cache_used=True,
                stale_cache=False,
            )
        response.raise_for_status()
        content_length = int(response.headers.get("content-length", "0") or "0")
        if content_length > MAX_RESPONSE_BYTES:
            raise ValueError("Official-source response exceeded the size limit")
        chunks: list[bytes] = []
        total = 0
        for chunk in response.iter_content(chunk_size=65_536):
            total += len(chunk)
            if total > MAX_RESPONSE_BYTES:
                raise ValueError("Official-source response exceeded the size limit")
            chunks.append(chunk)
        encoding = response.encoding or "utf-8"
        text = b"".join(chunks).decode(encoding, errors="strict")
        selected_headers = {
            key.lower(): value
            for key, value in response.headers.items()
            if key.lower() in {"etag", "last-modified", "content-type"}
        }
        entry = self.cache.put(
            url=final_url,
            text=text,
            status_code=response.status_code,
            headers=selected_headers,
            ttl_seconds=self.cache_ttl_seconds,
        )
        return HttpResult(
            url=final_url,
            text=text,
            status_code=response.status_code,
            headers=selected_headers,
            retrieved_at=entry.fetched_at,
            cache_used=False,
            stale_cache=False,
        )
