"""Dynamic headers, cookies, and token refresh hooks (no scraping)."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, MutableMapping, Optional

import requests

logger = logging.getLogger(__name__)


@dataclass
class AuthState:
    """Mutable auth material updated after refresh."""

    token: str = ""
    cookie: str = ""
    last_refresh_ts: float = field(default_factory=lambda: 0.0)


class HeaderManager:
    """
    Builds request headers from live auth state.
    Extend refresh_callback to call a login/refresh XHR you captured in DevTools.
    """

    def __init__(
        self,
        *,
        auth_header: str = "Authorization",
        auth_prefix: str = "Bearer",
        user_agent: str = (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        ),
        extra_headers: Optional[Dict[str, str]] = None,
        refresh_callback: Optional[Callable[[], None]] = None,
    ) -> None:
        self.auth_header = auth_header
        self.auth_prefix = auth_prefix
        self.user_agent = user_agent
        self.extra_headers = dict(extra_headers or {})
        self.state = AuthState()
        self._refresh_callback = refresh_callback

    def update_credentials(self, *, token: str = "", cookie: str = "") -> None:
        if token:
            self.state.token = token
        if cookie:
            self.state.cookie = cookie

    def build(self) -> Dict[str, str]:
        headers: Dict[str, str] = {
            "Accept": "application/json, text/plain, */*",
            "User-Agent": self.user_agent,
            **self.extra_headers,
        }
        if self.state.cookie:
            headers["Cookie"] = self.state.cookie
        if self.state.token:
            value = (
                f"{self.auth_prefix} {self.state.token}".strip()
                if self.auth_prefix
                else self.state.token
            )
            headers[self.auth_header] = value
        return headers

    def on_unauthorized(self, response: requests.Response) -> bool:
        """
        Detect expired/invalid session. Returns True if a refresh was attempted.
        Wire HASHFAME_REFRESH_URL + credentials in refresh_callback for production.
        """
        if response.status_code != 401:
            return False
        logger.warning("401 Unauthorized — attempting credential refresh hook.")
        if self._refresh_callback:
            self._refresh_callback()
            self.state.last_refresh_ts = time.time()
            return True
        logger.error(
            "No refresh_callback configured. Capture the refresh/login XHR in DevTools "
            "and implement AuthClient.refresh_session()."
        )
        return False


def merge_headers(base: MutableMapping[str, str], extra: Optional[Dict[str, str]]) -> Dict[str, str]:
    out = dict(base)
    if extra:
        out.update(extra)
    return out
