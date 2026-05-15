"""HTTP layer: retries, backoff, and polite pacing between calls."""

from __future__ import annotations

import logging
import time
from typing import Any, Dict, Optional

import requests

logger = logging.getLogger(__name__)


class RateLimitedSession:
    """Thin wrapper around requests with retry + delay."""

    def __init__(
        self,
        *,
        timeout: float = 30.0,
        max_retries: int = 4,
        backoff_seconds: float = 1.5,
        delay_between_requests: float = 0.75,
    ) -> None:
        self.timeout = timeout
        self.max_retries = max_retries
        self.backoff_seconds = backoff_seconds
        self.delay_between_requests = delay_between_requests
        self._session = requests.Session()
        self._last_request_mono: float = 0.0

    def _pace(self) -> None:
        now = time.monotonic()
        elapsed = now - self._last_request_mono
        if self.delay_between_requests > 0 and elapsed < self.delay_between_requests:
            time.sleep(self.delay_between_requests - elapsed)
        self._last_request_mono = time.monotonic()

    def request(
        self,
        method: str,
        url: str,
        *,
        headers: Optional[Dict[str, str]] = None,
        params: Optional[Dict[str, Any]] = None,
        json_body: Optional[Any] = None,
    ) -> requests.Response:
        self._pace()
        last_exc: Optional[Exception] = None
        for attempt in range(1, self.max_retries + 1):
            try:
                resp = self._session.request(
                    method.upper(),
                    url,
                    headers=headers,
                    params=params,
                    json=json_body,
                    timeout=self.timeout,
                )
                if resp.status_code == 429:
                    logger.warning("429 Too Many Requests — backing off (attempt %s).", attempt)
                    time.sleep(self.backoff_seconds * attempt)
                    continue
                if 500 <= resp.status_code < 600:
                    logger.warning(
                        "Server error %s — retrying (attempt %s).", resp.status_code, attempt
                    )
                    time.sleep(self.backoff_seconds * attempt)
                    continue
                return resp
            except requests.RequestException as exc:
                last_exc = exc
                logger.warning("Request error %s (attempt %s).", exc, attempt)
                time.sleep(self.backoff_seconds * attempt)
        raise RuntimeError(f"HTTP request failed after {self.max_retries} attempts") from last_exc
