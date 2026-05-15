#!/usr/bin/env python3
"""
HashFame influencer extraction — API-only pipeline entrypoint.

Architecture:
  HashFame Web App → browser XHR/Fetch → JSON REST API
      → this client (requests) → transform → Google Sheets (gspread)
"""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

from hashfame_pipeline.api_client import HashFameAPIClient
from hashfame_pipeline.auth import HeaderManager
from hashfame_pipeline.config import get_settings
from hashfame_pipeline.http import RateLimitedSession
from hashfame_pipeline.pipeline import run_pipeline
from hashfame_pipeline.sheets import SheetsWriter


def _configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%H:%M:%S",
    )


def main() -> int:
    _configure_logging()
    settings = get_settings()

    def _refresh_token_from_file() -> None:
        path = os.getenv("HASHFAME_TOKEN_PATH", "").strip()
        if not path:
            return
        p = Path(path)
        if p.is_file():
            token = p.read_text(encoding="utf-8").strip()
            headers.update_credentials(token=token)
            logging.getLogger(__name__).info("Reloaded bearer token from HASHFAME_TOKEN_PATH.")

    headers = HeaderManager(
        auth_header=settings.auth_header,
        auth_prefix=settings.auth_prefix,
        refresh_callback=_refresh_token_from_file,
    )
    headers.update_credentials(token=settings.auth_token, cookie=settings.cookie)

    http = RateLimitedSession(
        timeout=settings.http_timeout,
        max_retries=settings.max_retries,
        backoff_seconds=settings.retry_backoff,
        delay_between_requests=settings.request_delay,
    )

    client = HashFameAPIClient(settings, headers, http)
    sheets = SheetsWriter(settings)

    try:
        run_pipeline(settings, client, sheets)
    except Exception as exc:
        logging.exception("Pipeline failed: %s", exc)
        return 1
    print("Pipeline completed successfully.", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
