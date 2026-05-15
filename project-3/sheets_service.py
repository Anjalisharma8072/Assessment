"""Google Sheets append using gspread + google-auth."""

from __future__ import annotations

import logging
import os
from typing import Any, Dict, List, Type, Union

import gspread
import requests
import urllib3
from google.auth.transport.requests import AuthorizedSession, Request
from google.oauth2.service_account import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from gspread.client import Client
from gspread.http_client import HTTPClient
from gspread.utils import convert_credentials

from config import Settings

logger = logging.getLogger(__name__)

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]

HEADER = [
    "Product Name",
    "SKU",
    "Size",
    "Last Sale",
    "Bid",
    "Ask",
    "Volume",
    "Timestamp",
]


def _disable_insecure_warnings(verify: Union[bool, str]) -> None:
    if verify is False:
        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


def _flexible_http_client_class(verify: Union[bool, str]) -> Type[HTTPClient]:
    """
    Build an HTTPClient subclass that uses the same ``verify`` setting for:
    - OAuth token requests (oauth2.googleapis.com)
    - Sheets/Drive API calls

    Needed when a corporate TLS proxy re-signs traffic and the default CA bundle fails
    (SSL: CERTIFICATE_VERIFY_FAILED). Prefer GOOGLE_SSL_VERIFY=/path/to/corp+bundle.pem;
    disabling verify is a last resort.
    """

    class FlexibleHTTPClient(HTTPClient):
        def __init__(self, auth, session=None) -> None:
            self.auth = convert_credentials(auth)
            refresh_sess = requests.Session()
            refresh_sess.verify = verify
            auth_req = Request(session=refresh_sess)
            self.session = AuthorizedSession(self.auth, auth_request=auth_req)
            self.session.verify = verify
            self.timeout = None

    return FlexibleHTTPClient


def _authorize(settings: Settings) -> Client:
    verify = settings.google_ssl_verify
    _disable_insecure_warnings(verify)
    http_client_cls = _flexible_http_client_class(verify)

    cred_path = settings.google_credentials_path
    oauth_path = settings.google_oauth_client_secrets

    if cred_path and os.path.isfile(cred_path):
        creds = Credentials.from_service_account_file(cred_path, scopes=SCOPES)
        logger.info(
            "Authorizing gspread (TLS verify=%s). Prefer CA bundle over verify=False.",
            verify,
        )
        return Client(auth=creds, http_client=http_client_cls)

    if oauth_path and os.path.isfile(oauth_path):
        flow = InstalledAppFlow.from_client_secrets_file(oauth_path, SCOPES)
        creds = flow.run_local_server(port=0)
        return Client(auth=creds, http_client=http_client_cls)

    raise FileNotFoundError(
        "Missing Google credentials. Set GOOGLE_SHEETS_CREDENTIALS_PATH "
        "or GOOGLE_OAUTH_CLIENT_SECRETS_PATH in .env"
    )


def append_to_google_sheets(settings: Settings, rows: List[Dict[str, Any]]) -> int:
    """
    Append normalized rows to the configured worksheet.

    Each row dict must contain: product_name, sku, size, last_sale, bid, ask, volume, timestamp
    """
    if settings.sheets_skip:
        logger.warning("SHEETS_SKIP=1 -- not writing to Google Sheets.")
        return 0

    if not settings.spreadsheet_id:
        raise ValueError("GOOGLE_SHEETS_SPREADSHEET_ID is not set.")

    gc = _authorize(settings)
    sh = gc.open_by_key(settings.spreadsheet_id)

    try:
        ws = sh.worksheet(settings.worksheet_name)
    except gspread.WorksheetNotFound:
        ws = sh.add_worksheet(title=settings.worksheet_name, rows=2000, cols=12)

    if not ws.row_values(1):
        ws.append_row(HEADER, value_input_option="USER_ENTERED")
        logger.info("Wrote header row.")

    table_rows: List[List[Any]] = []
    for r in rows:
        table_rows.append(
            [
                r["product_name"],
                r["sku"],
                r["size"],
                r["last_sale"],
                r["bid"],
                r["ask"],
                r["volume"],
                r["timestamp"],
            ]
        )

    if table_rows:
        ws.append_rows(table_rows, value_input_option="USER_ENTERED")
    logger.info("Appended %s data rows to worksheet '%s'.", len(table_rows), settings.worksheet_name)
    return len(table_rows)
