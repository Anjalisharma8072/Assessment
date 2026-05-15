"""Append structured rows to Google Sheets via gspread."""

from __future__ import annotations

import logging
import os
from typing import Iterable, List, Optional

import gspread
from google.oauth2.service_account import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

from hashfame_pipeline.config import Settings
from hashfame_pipeline.models import InfluencerRecord

logger = logging.getLogger(__name__)

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]

HEADER_ROW = ["Name", "Handle", "Followers", "Engagement Rate", "Category", "Image URL"]


class SheetsWriter:
    """Production-style writer: ensure headers once, then append batches."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._ws: Optional[gspread.Worksheet] = None

    def _authorize(self) -> gspread.Client:
        cred_path = self.settings.google_credentials_path
        oauth_path = self.settings.google_oauth_client_secrets

        if cred_path and os.path.isfile(cred_path):
            creds = Credentials.from_service_account_file(cred_path, scopes=SCOPES)
            return gspread.authorize(creds)

        if oauth_path and os.path.isfile(oauth_path):
            flow = InstalledAppFlow.from_client_secrets_file(oauth_path, SCOPES)
            creds = flow.run_local_server(port=0)
            return gspread.authorize(creds)

        raise FileNotFoundError(
            "Set GOOGLE_SHEETS_CREDENTIALS_PATH (service account JSON) or "
            "GOOGLE_OAUTH_CLIENT_SECRETS_PATH (OAuth client secrets JSON)."
        )

    def connect(self) -> None:
        if not self.settings.spreadsheet_id:
            raise ValueError("GOOGLE_SHEETS_SPREADSHEET_ID is required.")
        gc = self._authorize()
        sh = gc.open_by_key(self.settings.spreadsheet_id)
        try:
            self._ws = sh.worksheet(self.settings.worksheet_name)
        except gspread.WorksheetNotFound:
            self._ws = sh.add_worksheet(title=self.settings.worksheet_name, rows=2000, cols=10)
        logger.info("Connected to spreadsheet %s / %s", self.settings.spreadsheet_id, self.settings.worksheet_name)

    def ensure_header_row(self) -> None:
        assert self._ws is not None
        existing = self._ws.row_values(1)
        if not existing:
            self._ws.append_row(HEADER_ROW, value_input_option="USER_ENTERED")
            logger.info("Wrote header row.")
            return
        if existing[: len(HEADER_ROW)] != HEADER_ROW:
            logger.warning("First row differs from expected headers; leaving as-is.")

    def append_records(self, records: Iterable[InfluencerRecord]) -> int:
        assert self._ws is not None
        rows: List[list] = [r.to_sheet_row() for r in records]
        if not rows:
            return 0
        self._ws.append_rows(rows, value_input_option="USER_ENTERED")
        return len(rows)
