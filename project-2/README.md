# Project 2 — HashFame API pipeline (no HTML scraping)

Fetches influencer-style data using **HTTP only** (`requests`): configurable endpoints (from browser DevTools), optional **mock mode**, normalization, and append to **Google Sheets** via **gspread** + **google-auth**. No Selenium / BeautifulSoup.

## Prerequisites

- **Python 3.10+**
- **Google Cloud** project with **Sheets API** + **Drive API** enabled (for real Sheet writes), **or** run with `SHEETS_SKIP=1` to skip Sheets.

## Setup

1. Go to the project folder:

   ```powershell
   cd C:\Users\Dell\Documents\Assessement\project-2
   ```

2. Create and activate a virtual environment (recommended):

   ```powershell
   python -m venv .venv
   .venv\Scripts\activate
   ```

3. Install dependencies:

   ```powershell
   pip install -r requirements.txt
   ```

4. Create your environment file:

   ```powershell
   copy .env.example .env
   ```

5. Edit **`.env`**:

   - **`HASHFAME_USE_MOCK=1`** — uses synthetic data (no live HashFame API required).
   - **`SHEETS_SKIP=1`** — prints rows only; no Google credentials needed.
   - For **real** HashFame traffic: set `HASHFAME_USE_MOCK=0`, fill `HASHFAME_API_BASE`, `HASHFAME_SEARCH_PATH`, cookies/token from Chrome **Network → Fetch/XHR** on [https://hashfame.com/find-influencers](https://hashfame.com/find-influencers).
   - For **Sheets**: set `GOOGLE_SHEETS_CREDENTIALS_PATH` (service account JSON), `GOOGLE_SHEETS_SPREADSHEET_ID`, share the spreadsheet with the service account email, `SHEETS_SKIP=0`.

### Corporate SSL (Google token / Sheets)

If you see `CERTIFICATE_VERIFY_FAILED` to `oauth2.googleapis.com`, either:

- Point TLS at a **combined CA PEM**: add support in your environment the same way as project-3 (`GOOGLE_SSL_VERIFY`), **or**
- Ask IT for the proper CA bundle for Python.

(Project 2’s `sheets` module can be extended like project-3 if you hit the same issue.)

## Run

```powershell
cd C:\Users\Dell\Documents\Assessement\project-2
.venv\Scripts\activate
python main.py
```

### Quick dry run (no Sheets, mock API)

In `.env`:

```env
HASHFAME_USE_MOCK=1
SHEETS_SKIP=1
```

Then:

```powershell
python main.py
```

You should see per-category lines such as `Fetching Mega influencers...` and `20 records saved`.

## Project layout

| Path | Role |
|------|------|
| `main.py` | Entry point |
| `hashfame_pipeline/` | Config, HTTP client, auth headers, transform, Sheets writer, pipeline |
| `.env.example` | All environment variables |
| `requirements.txt` | Python dependencies |

## Important

- The public **find-influencers URL alone is not “API credentials”**; you still need captured XHR URLs/headers for live mode, plus Google credentials for Sheets.
- Respect HashFame’s **Terms of Use** and only access data you are allowed to use.
