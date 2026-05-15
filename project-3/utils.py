"""Shared helpers: logging setup, pacing, and HTTP retry wrapper."""

from __future__ import annotations

import logging
import time
from typing import Any, Callable, TypeVar

T = TypeVar("T")


def setup_logging(level: int = logging.INFO) -> None:
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%H:%M:%S",
    )


def rate_limit_sleep(seconds: float, reason: str = "rate limit") -> None:
    """Polite delay between outbound HTTP calls (pipeline safety)."""
    if seconds <= 0:
        return
    logging.getLogger(__name__).debug("Sleeping %.2fs (%s)", seconds, reason)
    time.sleep(seconds)


def with_retries(
    fn: Callable[[], T],
    *,
    attempts: int = 3,
    backoff_seconds: float = 1.0,
    operation: str = "operation",
) -> T:
    """Run `fn` up to `attempts` times with linear backoff on failure."""
    logger = logging.getLogger(__name__)
    last_exc: Exception | None = None
    for i in range(1, attempts + 1):
        try:
            return fn()
        except Exception as exc:
            last_exc = exc
            logger.warning("%s failed (attempt %s/%s): %s", operation, i, attempts, exc)
            if i < attempts:
                time.sleep(backoff_seconds * i)
    assert last_exc is not None
    raise last_exc
