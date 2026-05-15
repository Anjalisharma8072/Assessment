"""Orchestrates category loops, pagination, transform, and sheet writes."""

from __future__ import annotations

import logging
from typing import List

from hashfame_pipeline.api_client import HashFameAPIClient
from hashfame_pipeline.config import CATEGORY_DEFINITIONS, Settings
from hashfame_pipeline.models import InfluencerRecord
from hashfame_pipeline.sheets import SheetsWriter
from hashfame_pipeline.transform import parse_items_page

logger = logging.getLogger(__name__)


def run_pipeline(
    settings: Settings,
    client: HashFameAPIClient,
    sheets: SheetsWriter,
) -> None:
    """
    For each category: paginate hidden API until INFLUENCERS_PER_CATEGORY rows collected,
    append to Google Sheet, log progress.
    """
    if not settings.sheets_skip:
        sheets.connect()
        sheets.ensure_header_row()
    else:
        logger.warning("SHEETS_SKIP=1 -- printing rows only (no Google Sheets I/O).")

    page_size = min(25, max(5, settings.influencers_per_category))

    for cat in CATEGORY_DEFINITIONS:
        label = cat["label"]
        slug = cat["slug"]
        print(f"Fetching {label}...", flush=True)
        logger.info("Starting category slug=%s label=%s", slug, label)

        collected: List[InfluencerRecord] = []
        page = 1

        while len(collected) < settings.influencers_per_category:
            payload = client.fetch_page(
                category_slug=slug,
                category_label=label,
                page=page,
                page_size=page_size,
            )
            batch, has_next = parse_items_page(
                payload,
                category_label=label,
                paths=settings.json_paths,
                page_size=page_size,
            )
            if not batch:
                logger.warning("Empty page for %s page=%s — stopping pagination.", slug, page)
                break
            need = settings.influencers_per_category - len(collected)
            collected.extend(batch[:need])
            if len(collected) >= settings.influencers_per_category:
                break
            if not has_next:
                logger.info("API indicates no further pages for %s.", slug)
                break
            page += 1

        n = len(collected)
        if settings.sheets_skip:
            for r in collected:
                print(r.to_sheet_row(), flush=True)
            print(f"{n} records saved", flush=True)
        else:
            n = sheets.append_records(collected)
            print(f"{n} records saved", flush=True)
        logger.info("Category %s complete: appended %s rows.", slug, n)
