"""Product catalog fetch, per-SKU detail merge, normalization, and analytics."""

from __future__ import annotations

import json
import logging
import statistics
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from api_client import ApiClient
from config import Settings
from utils import rate_limit_sleep

logger = logging.getLogger(__name__)


def _utc_timestamp() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def fetch_products(settings: Settings, client: ApiClient) -> List[Dict[str, Any]]:
    """
    Fetch product list (HTTP to sample API, or local mock catalog when USE_MOCK=1).
    Returns lightweight dicts: at minimum ``id`` and ``name``/``title``.
    """
    if settings.use_mock:
        path: Path = settings.mock_catalog_path
        logger.info("MOCK: loading product catalog from %s (simulates GET body)", path)
        with path.open(encoding="utf-8") as fh:
            payload = json.load(fh)
        products = payload.get("products", [])
        logger.info("MOCK: loaded %s products", len(products))
        return products[: settings.max_products]

    params = {"limit": settings.max_products, "select": "id,title,price,stock,brand,category"}
    data = client.get_json(settings.products_list_url, params=params)
    items = data.get("products", [])
    logger.info("HTTP: fetched %s products from remote list endpoint", len(items))
    return items


def fetch_product_details(
    settings: Settings,
    client: ApiClient,
    product_id: Any,
    summary: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Fetch detail payload for one product id.
    In mock mode, resolves from the local catalog; otherwise performs HTTP GET.
    """
    if settings.use_mock:
        rate_limit_sleep(settings.request_delay_seconds, "mock pacing")
        path = settings.mock_catalog_path
        with path.open(encoding="utf-8") as fh:
            payload = json.load(fh)
        pid = str(product_id)
        for p in payload.get("products", []):
            if str(p.get("id")) == pid:
                logger.info("MOCK: resolved details for id=%s", pid)
                merged = dict(p)
                if summary:
                    merged.update({k: v for k, v in summary.items() if k not in merged})
                return merged
        logger.warning("MOCK: product id=%s not found in catalog", pid)
        return {"id": product_id, "name": summary.get("name") if summary else "Unknown"}

    rate_limit_sleep(settings.request_delay_seconds, "HTTP pacing")
    url = settings.product_detail_url_template.format(product_id=product_id)
    detail = client.get_json(url)
    if summary:
        detail = {**summary, **detail}
    logger.info("HTTP: fetched detail for id=%s", product_id)
    return detail


def normalize_data(raw: Dict[str, Any]) -> Dict[str, Any]:
    """
    Map heterogeneous API / mock payloads into the canonical row schema for Sheets.

    Expected output keys:
    product_name, sku, size, last_sale, bid, ask, volume, timestamp
    """
    pid = raw.get("id")
    sku = str(pid) if pid is not None else ""

    # DummyJSON shape vs mock file shape
    name = raw.get("name") or raw.get("title") or "Unnamed Product"

    if "lastSale" in raw and raw.get("lastSale") is not None:
        last_sale = float(raw["lastSale"])
        bid = float(raw.get("bid", last_sale * 0.95))
        ask = float(raw.get("ask", last_sale * 1.05))
        sizes = raw.get("sizes") or []
        size_str = ", ".join(str(s) for s in sizes) if sizes else "N/A"
        volume = int(raw.get("volume", 0))
    else:
        price = float(raw.get("price") or 0)
        stock = int(raw.get("stock") or 0)
        jitter = 1.0 + (hash(sku) % 7) / 100.0
        last_sale = round(price * jitter, 2)
        bid = round(price * 0.94, 2)
        ask = round(price * 1.08, 2)
        volume = max(1, stock * 5 + (hash(sku) % 50))
        base = 7 + (abs(hash(sku)) % 4)
        size_str = ",".join(str(base + i) for i in range(3))

    row = {
        "product_name": str(name),
        "sku": sku,
        "size": size_str,
        "last_sale": last_sale,
        "bid": bid,
        "ask": ask,
        "volume": volume,
        "timestamp": _utc_timestamp(),
    }
    return row


def analyze_market_data(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Extra analytics for interview / ops dashboards.

    Computes:
    - average_last_sale: mean of last sale prices
    - average_bid_ask_spread: mean(ask - bid)
    - demand_score: volume-based score in [0, 100]
    - volatility_score: simple price dispersion (or simulated when n < 2)
    """
    if not rows:
        return {
            "average_last_sale": None,
            "average_bid_ask_spread": None,
            "demand_score": None,
            "volatility_score": None,
            "notes": "no rows",
        }

    last_sales = [float(r["last_sale"]) for r in rows]
    spreads = [float(r["ask"]) - float(r["bid"]) for r in rows]
    volumes = [int(r["volume"]) for r in rows]

    avg_price = statistics.mean(last_sales)
    avg_spread = statistics.mean(spreads)

    max_vol = max(volumes) if volumes else 1
    demand = round(100.0 * statistics.mean(min(1.0, v / max_vol) for v in volumes), 2)

    if len(last_sales) >= 2:
        vol_score = round(statistics.pstdev(last_sales), 4)
    else:
        # Simulated mild volatility when sample too small
        vol_score = round(abs(spreads[0]) / max(last_sales[0], 1e-6) * 10.0, 4)

    return {
        "average_last_sale": round(avg_price, 2),
        "average_bid_ask_spread": round(avg_spread, 2),
        "demand_score": demand,
        "volatility_score": vol_score,
        "sample_size": len(rows),
    }
