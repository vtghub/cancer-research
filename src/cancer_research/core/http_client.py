"""Shared HTTP helper for connectors: disk-backed caching + retry/backoff.

Every connector talks to a free, keyless (or free-registration) public API. To be a
good citizen of those free services and to keep tests/CI network-free, every GET here
is cached to disk (keyed by URL+params) and retried with jittered exponential backoff
on transient failures (network errors, 429, 5xx).
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any

import httpx
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_random_exponential

DEFAULT_CACHE_DIR = Path(os.environ.get("CANCER_RESEARCH_CACHE_DIR", ".cache"))
DEFAULT_TIMEOUT = 20.0


def _cache_key(url: str, params: dict[str, Any] | None) -> str:
    raw = url + "?" + json.dumps(params or {}, sort_keys=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _is_retryable(exc: BaseException) -> bool:
    if isinstance(exc, httpx.TransportError):
        return True
    if isinstance(exc, httpx.HTTPStatusError):
        status = exc.response.status_code
        return status == 429 or status >= 500
    return False


class CachingHttpClient:
    """A thin httpx wrapper: GET/POST with disk caching and retry/backoff.

    Not thread-safe by design (connectors are called sequentially per entity by the
    Pipeline in this pass); cache files are plain JSON, one per request.
    """

    def __init__(
        self,
        base_url: str = "",
        headers: dict[str, str] | None = None,
        cache_dir: Path | None = None,
        timeout: float = DEFAULT_TIMEOUT,
    ) -> None:
        self.base_url = base_url
        self.headers = headers or {}
        self.cache_dir = cache_dir or DEFAULT_CACHE_DIR
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.timeout = timeout

    def _cache_path(self, url: str, params: dict[str, Any] | None) -> Path:
        return self.cache_dir / f"{_cache_key(url, params)}.json"

    def _read_cache(self, path: Path) -> Any | None:
        if not path.exists():
            return None
        try:
            return json.loads(path.read_text())
        except (json.JSONDecodeError, OSError):
            return None

    def _write_cache(self, path: Path, data: Any) -> None:
        try:
            path.write_text(json.dumps(data))
        except OSError:
            pass  # cache is best-effort; never fail the request over a write error

    @retry(
        retry=retry_if_exception(_is_retryable),
        wait=wait_random_exponential(multiplier=1, max=20),
        stop=stop_after_attempt(4),
        reraise=True,
    )
    def get_json(
        self,
        path: str,
        params: dict[str, Any] | None = None,
        use_cache: bool = True,
    ) -> Any:
        url = f"{self.base_url}{path}"
        cache_path = self._cache_path(url, params)
        if use_cache:
            cached = self._read_cache(cache_path)
            if cached is not None:
                return cached

        with httpx.Client(headers=self.headers, timeout=self.timeout) as client:
            response = client.get(url, params=params)
            response.raise_for_status()
            data = response.json()

        if use_cache:
            self._write_cache(cache_path, data)
        return data

    @retry(
        retry=retry_if_exception(_is_retryable),
        wait=wait_random_exponential(multiplier=1, max=20),
        stop=stop_after_attempt(4),
        reraise=True,
    )
    def post_json(
        self,
        path: str,
        json_body: dict[str, Any],
        use_cache: bool = True,
    ) -> Any:
        url = f"{self.base_url}{path}"
        cache_path = self._cache_path(url, json_body)
        if use_cache:
            cached = self._read_cache(cache_path)
            if cached is not None:
                return cached

        with httpx.Client(headers=self.headers, timeout=self.timeout) as client:
            response = client.post(url, json=json_body)
            response.raise_for_status()
            data = response.json()

        if use_cache:
            self._write_cache(cache_path, data)
        return data

    def get_bytes(self, url: str, use_cache: bool = True) -> bytes:
        cache_path = self.cache_dir / f"{_cache_key(url, None)}.bin"
        if use_cache and cache_path.exists():
            return cache_path.read_bytes()

        with httpx.Client(timeout=self.timeout) as client:
            response = client.get(url)
            response.raise_for_status()
            data = response.content

        if use_cache:
            try:
                cache_path.write_bytes(data)
            except OSError:
                pass
        return data
