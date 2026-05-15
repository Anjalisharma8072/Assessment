"""Environment-driven configuration for the market data pipeline."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Union

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

PROJECT_ROOT = Path(__file__).resolve().parent


def _env_bool(key: str, default: bool = False) -> bool:
    v = os.getenv(key)
    if v is None:
        return default
    return v.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(key: str, default: int) -> int:
    v = os.getenv(key)
    if not v:
        return default
    return int(v)


def _env_float(key: str, default: float) -> float:
    v = os.getenv(key)
    if not v:
        return default
    return float(v)


def _env_str(key: str, default: str = "") -> str:
    v = os.getenv(key)
    return default if v is None else v.strip()


def parse_requests_verify(env_value: str) -> Union[bool, str]:
    """
    For requests ``verify`` param: True, False, or path to a CA bundle PEM.

    GOOGLE_SSL_VERIFY=0 / false -> disable verify (corporate MITM workaround; dev only).
    GOOGLE_SSL_VERIFY=/path/to/bundle.pem -> use that CA bundle (preferred in enterprises).
    """
    v = env_value.strip().strip('"').strip("'")
    if not v:
        return True
    low = v.lower()
    if low in ("0", "false", "no", "off"):
        return False
    if os.path.isfile(v):
        return v
    return True


@dataclass
class Settings:
    use_mock: bool = _env_bool("USE_MOCK", True)
    products_list_url: str = os.getenv(
        "PRODUCTS_LIST_URL",
        "https://dummyjson.com/products",
    )
    product_detail_url_template: str = os.getenv(
        "PRODUCT_DETAIL_URL_TEMPLATE",
        "https://dummyjson.com/products/{product_id}",
    )
    mock_catalog_path: Path = PROJECT_ROOT / "data" / "mock_products.json"

    google_credentials_path: str = os.getenv("GOOGLE_SHEETS_CREDENTIALS_PATH", "")
    google_oauth_client_secrets: str = os.getenv("GOOGLE_OAUTH_CLIENT_SECRETS_PATH", "")
    spreadsheet_id: str = os.getenv("GOOGLE_SHEETS_SPREADSHEET_ID", "")
    worksheet_name: str = os.getenv("GOOGLE_SHEETS_WORKSHEET_NAME", "MarketData")
    sheets_skip: bool = _env_bool("SHEETS_SKIP", False)
    # requests ``verify`` for Google OAuth + Sheets/Drive (see parse_requests_verify)
    google_ssl_verify: Union[bool, str] = True
    # requests ``verify`` for product catalog HTTP (DummyJSON)
    http_verify: Union[bool, str] = True

    http_timeout: float = _env_float("HTTP_TIMEOUT_SECONDS", 25.0)
    http_max_retries: int = _env_int("HTTP_MAX_RETRIES", 3)
    http_retry_backoff: float = _env_float("HTTP_RETRY_BACKOFF_SECONDS", 1.0)
    request_delay_seconds: float = _env_float("REQUEST_DELAY_SECONDS", 0.5)

    max_products: int = _env_int("MAX_PRODUCTS", 8)


def get_settings() -> Settings:
    s = Settings()
    s.google_ssl_verify = parse_requests_verify(_env_str("GOOGLE_SSL_VERIFY", "1"))
    s.http_verify = parse_requests_verify(_env_str("HTTP_SSL_VERIFY", "1"))
    return s
