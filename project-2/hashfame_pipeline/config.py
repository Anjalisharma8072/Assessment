"""Load settings from environment (and optional .env file)."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass


def _env_bool(key: str, default: bool = False) -> bool:
    val = os.getenv(key)
    if val is None:
        return default
    return val.strip().lower() in {"1", "true", "yes", "on"}


def _env_float(key: str, default: float) -> float:
    raw = os.getenv(key)
    if raw is None or raw.strip() == "":
        return default
    return float(raw)


def _env_int(key: str, default: int) -> int:
    raw = os.getenv(key)
    if raw is None or raw.strip() == "":
        return default
    return int(raw)


@dataclass
class Settings:
    """Pipeline configuration discovered from DevTools + deployment secrets."""

    api_base: str = field(default_factory=lambda: os.getenv("HASHFAME_API_BASE", "").rstrip("/"))
    search_path: str = field(
        default_factory=lambda: os.getenv("HASHFAME_SEARCH_PATH", "/influencers/search")
    )
    http_method: str = field(default_factory=lambda: os.getenv("HASHFAME_HTTP_METHOD", "GET").upper())
    cookie: str = field(default_factory=lambda: os.getenv("HASHFAME_COOKIE", ""))
    auth_token: str = field(default_factory=lambda: os.getenv("HASHFAME_AUTH_TOKEN", ""))
    auth_header: str = field(default_factory=lambda: os.getenv("HASHFAME_AUTH_HEADER", "Authorization"))
    auth_prefix: str = field(default_factory=lambda: os.getenv("HASHFAME_AUTH_PREFIX", "Bearer").strip())
    post_body_template: Optional[str] = field(
        default_factory=lambda: os.getenv("HASHFAME_POST_BODY_TEMPLATE") or None
    )
    use_mock: bool = field(default_factory=lambda: _env_bool("HASHFAME_USE_MOCK", False))

    http_timeout: float = field(default_factory=lambda: _env_float("HTTP_TIMEOUT_SECONDS", 30.0))
    max_retries: int = field(default_factory=lambda: _env_int("HTTP_MAX_RETRIES", 4))
    retry_backoff: float = field(default_factory=lambda: _env_float("HTTP_RETRY_BACKOFF_SECONDS", 1.5))
    request_delay: float = field(default_factory=lambda: _env_float("REQUEST_DELAY_SECONDS", 0.75))

    influencers_per_category: int = field(
        default_factory=lambda: _env_int("INFLUENCERS_PER_CATEGORY", 20)
    )

    google_credentials_path: str = field(
        default_factory=lambda: os.getenv("GOOGLE_SHEETS_CREDENTIALS_PATH", "")
    )
    google_oauth_client_secrets: str = field(
        default_factory=lambda: os.getenv("GOOGLE_OAUTH_CLIENT_SECRETS_PATH", "")
    )
    spreadsheet_id: str = field(default_factory=lambda: os.getenv("GOOGLE_SHEETS_SPREADSHEET_ID", ""))
    worksheet_name: str = field(
        default_factory=lambda: os.getenv("GOOGLE_SHEETS_WORKSHEET_NAME", "Influencers")
    )
    sheets_skip: bool = field(default_factory=lambda: _env_bool("SHEETS_SKIP", False))

    # JSON dot-paths for extraction (override when real API shape is known)
    json_paths: Dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        raw = os.getenv("HASHFAME_JSON_PATHS_JSON")
        if raw:
            try:
                self.json_paths = json.loads(raw)
            except json.JSONDecodeError:
                pass


# Categories shown in product UI → API slugs (edit slugs after DevTools capture)
CATEGORY_DEFINITIONS: List[Dict[str, str]] = [
    {"label": "Mega influencers", "slug": "mega"},
    {"label": "Micro influencers", "slug": "micro"},
    {"label": "Macro influencers", "slug": "macro"},
    {"label": "Instagram influencers", "slug": "instagram"},
    {"label": "YouTube influencers", "slug": "youtube"},
    {"label": "Arts influencers", "slug": "arts"},
]

# Default response mapping (mock + common REST shapes); override via HASHFAME_JSON_PATHS_JSON
DEFAULT_JSON_PATHS: Dict[str, str] = {
    "items_root": "data.items",
    "handle": "username",
    "name": "displayName",
    "followers": "followers",
    "engagement": "engagementRate",
    "image": "avatar",
    "next_flag": "data.hasNext",
}


def get_settings() -> Settings:
    s = Settings()
    if not s.json_paths:
        s.json_paths = dict(DEFAULT_JSON_PATHS)
    else:
        merged = dict(DEFAULT_JSON_PATHS)
        merged.update(s.json_paths)
        s.json_paths = merged
    return s
