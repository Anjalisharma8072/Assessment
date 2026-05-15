"""Deterministic synthetic API pages for local / CI runs (no static mega-dataset)."""

from __future__ import annotations

import hashlib
from typing import Any, Dict, List


def _seed_slug(category_slug: str, page: int, idx: int) -> int:
    h = hashlib.sha256(f"{category_slug}|{page}|{idx}".encode()).hexdigest()
    return int(h[:8], 16)


def build_mock_page(
    *,
    category_slug: str,
    category_label: str,
    page: int,
    page_size: int = 10,
) -> Dict[str, Any]:
    """Build one page of influencer-like JSON (numeric fields derived from seeds)."""
    items: List[Dict[str, Any]] = []
    for i in range(page_size):
        seed = _seed_slug(category_slug, page, i)
        followers = 5_000 + (seed % 2_500_000)
        engagement = 0.005 + (seed % 1000) / 10000.0
        handle = f"{category_slug}_creator_{page}_{i}"
        items.append(
            {
                "username": handle,
                "displayName": f"{category_label.split()[0]} Star {page}-{i}",
                "followers": followers,
                "engagementRate": engagement,
                "avatar": f"https://example.cdn/hashfame/mock/{handle}.jpg",
            }
        )
    return {
        "data": {
            "items": items,
            "hasNext": page < 5,
            "page": page,
            "category": category_slug,
        }
    }
