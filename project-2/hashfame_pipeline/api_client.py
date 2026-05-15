"""HashFame REST client — mirrors XHR/Fetch captured in DevTools (no DOM)."""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, Optional

from hashfame_pipeline.auth import HeaderManager
from hashfame_pipeline.config import Settings
from hashfame_pipeline.http import RateLimitedSession
from hashfame_pipeline.mock_api import build_mock_page

logger = logging.getLogger(__name__)


class HashFameAPIClient:
    """
    Executes the same HTTP contract the browser uses.
    Query params and POST JSON are templates so you can align with real URLs without code changes.
    """

    def __init__(
        self,
        settings: Settings,
        headers: HeaderManager,
        http: RateLimitedSession,
    ) -> None:
        self.settings = settings
        self.headers = headers
        self.http = http

    def _build_url(self) -> str:
        base = self.settings.api_base or "https://mock.local"
        path = self.settings.search_path if self.settings.search_path.startswith("/") else f"/{self.settings.search_path}"
        return f"{base.rstrip('/')}{path}"

    def _build_post_json(self, *, category_slug: str, page: int, page_size: int) -> Optional[Dict[str, Any]]:
        tpl = self.settings.post_body_template
        if not tpl:
            return {
                "category": category_slug,
                "page": page,
                "pageSize": page_size,
            }
        try:
            body = tpl.format(category=category_slug, page=page, page_size=page_size)
            return json.loads(body)
        except json.JSONDecodeError as exc:
            logger.error("Invalid HASHFAME_POST_BODY_TEMPLATE JSON: %s", exc)
            return {
                "category": category_slug,
                "page": page,
                "pageSize": page_size,
            }

    def fetch_page(
        self,
        *,
        category_slug: str,
        category_label: str,
        page: int,
        page_size: int = 10,
    ) -> Dict[str, Any]:
        if self.settings.use_mock:
            logger.debug("Mock API page %s category=%s", page, category_slug)
            return build_mock_page(
                category_slug=category_slug,
                category_label=category_label,
                page=page,
                page_size=page_size,
            )

        url = self._build_url()
        hdrs = self.headers.build()
        method = self.settings.http_method

        params: Optional[Dict[str, Any]] = None
        json_body: Optional[Dict[str, Any]] = None
        if method == "GET":
            params = {
                "category": category_slug,
                "page": str(page),
                "pageSize": str(page_size),
            }
        else:
            json_body = self._build_post_json(category_slug=category_slug, page=page, page_size=page_size)

        resp = self.http.request(method, url, headers=hdrs, params=params, json_body=json_body)

        if resp.status_code == 401 and self.headers.on_unauthorized(resp):
            hdrs = self.headers.build()
            resp = self.http.request(method, url, headers=hdrs, params=params, json_body=json_body)

        if resp.status_code != 200:
            raise RuntimeError(f"API error {resp.status_code}: {resp.text[:500]}")

        try:
            return resp.json()
        except json.JSONDecodeError as exc:
            raise RuntimeError("Response was not valid JSON") from exc
