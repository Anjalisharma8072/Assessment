"""Thin HTTP client with retries (requests only)."""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional, Union

import requests
import urllib3

from config import Settings
from utils import with_retries

logger = logging.getLogger(__name__)


def _maybe_disable_insecure_warnings(verify: Union[bool, str]) -> None:
    if verify is False:
        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


class ApiClient:
    """Small wrapper around requests.Session for JSON GET calls."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._session = requests.Session()
        self._session.verify = settings.http_verify
        _maybe_disable_insecure_warnings(settings.http_verify)
        self._session.headers.update(
            {
                "Accept": "application/json",
                "User-Agent": "MarketDataPipeline/1.0 (+https://example.local)",
            }
        )

    def get_json(self, url: str, *, params: Optional[Dict[str, Any]] = None) -> Any:
        """GET URL and parse JSON with retry + timeout."""

        def _call() -> Any:
            resp = self._session.get(
                url,
                params=params,
                timeout=self.settings.http_timeout,
            )
            resp.raise_for_status()
            return resp.json()

        return with_retries(
            _call,
            attempts=self.settings.http_max_retries,
            backoff_seconds=self.settings.http_retry_backoff,
            operation=f"GET {url}",
        )
