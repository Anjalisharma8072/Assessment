#!/usr/bin/env python3
"""
Market Data Intelligence Pipeline — entry point.

Flow:
  fetch products -> fetch per-product detail -> normalize -> analyze -> Google Sheets
"""

from __future__ import annotations

import json
import logging
import sys
from typing import Any, Dict, List, Optional

from api_client import ApiClient
from config import Settings, get_settings
import market_service as msvc
from sheets_service import append_to_google_sheets as _append_to_google_sheets
from utils import setup_logging


def fetch_products(
    settings: Optional[Settings] = None,
    client: Optional[ApiClient] = None,
) -> List[Dict[str, Any]]:
    """Load product catalog (HTTP or mock). Optional args reuse a shared ``ApiClient``."""
    settings = settings or get_settings()
    client = client or ApiClient(settings)
    return msvc.fetch_products(settings, client)


def fetch_product_details(
    product_id: Any,
    summary: Optional[Dict[str, Any]] = None,
    *,
    settings: Optional[Settings] = None,
    client: Optional[ApiClient] = None,
) -> Dict[str, Any]:
    """Fetch one product's market payload. Pass ``settings``/``client`` to avoid new sessions."""
    settings = settings or get_settings()
    client = client or ApiClient(settings)
    return msvc.fetch_product_details(settings, client, product_id, summary=summary)


def normalize_data(raw_data: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize a raw product/detail dict into a sheet-ready row."""
    return msvc.normalize_data(raw_data)


def analyze_market_data(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Compute aggregate market metrics (see ``market_service.analyze_market_data``)."""
    return msvc.analyze_market_data(rows)


def append_to_google_sheets(data: List[Dict[str, Any]]) -> int:
    """Append normalized rows to the configured Google Sheet."""
    return _append_to_google_sheets(get_settings(), data)


def main() -> int:
    setup_logging()
    log = logging.getLogger("pipeline")
    settings = get_settings()
    client = ApiClient(settings)

    try:
        log.info("Starting pipeline (USE_MOCK=%s)", settings.use_mock)
        catalog = fetch_products(settings, client)
        rows: List[Dict[str, Any]] = []
        for item in catalog:
            pid = item.get("id")
            raw_detail = fetch_product_details(pid, summary=item, settings=settings, client=client)
            rows.append(normalize_data(raw_detail))
        log.info("Normalized %s rows", len(rows))

        insights = analyze_market_data(rows)
        log.info("Market analysis: %s", json.dumps(insights, indent=2))
        print("\n--- analyze_market_data() ---", flush=True)
        print(json.dumps(insights, indent=2), flush=True)

        appended = append_to_google_sheets(rows)
        log.info("Sheets append complete (%s rows).", appended)
        print("\nPipeline finished OK.", flush=True)
        return 0
    except Exception as exc:
        logging.exception("Pipeline failed: %s", exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
