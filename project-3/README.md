# Project 3 — Market data pipeline (HTTP + Google Sheets)

Fetches a **product catalog** and per-item **market fields**, normalizes rows, runs **`analyze_market_data()`**, and appends to **Google Sheets**. Uses **`requests`** only (no browser automation). Mock data or public **DummyJSON** sample APIs stand in for a closed marketplace API.

## Prerequisites

- **Python 3.10+**
- **Google Sheets**: service account JSON **or** OAuth client secrets, spreadsheet shared with the service account (if using a service account).

## Setup

1. Open the project directory:

   ```powershell
   cd C:\Users\Dell\Documents\Assessement\project-3
   ```

2. Virtual environment (recommended):

   ```powershell
   python -m venv .venv
   .venv\Scripts\activate
   ```

3. Install dependencies:

   ```powershell
   pip install -r requirements.txt
   ```

4. Environment file:

   ```powershell
   copy .env.example .env
   ```

5. Edit **`.env`**:

   | Variable | Typical use |
   |----------|-------------|
   | `USE_MOCK` | `1` = read `data/mock_products.json`; `0` = HTTP to DummyJSON |
   | `GOOGLE_SHEETS_CREDENTIALS_PATH` | Path to service account `.json` |
   | `GOOGLE_SHEETS_SPREADSHEET_ID` | ID from the sheet URL |
   | `GOOGLE_SHEETS_WORKSHEET_NAME` | Tab name to append to |
   | `SHEETS_SKIP` | `1` = skip Google (console-only run) |
   | `GOOGLE_SSL_VERIFY` | `1` default; **`0`** if corporate SSL inspection breaks Python→Google TLS (dev only). Prefer a **`.pem` CA bundle path** when IT provides one. |
   | `HTTP_SSL_VERIFY` | Same idea for DummyJSON when `USE_MOCK=0` |

### If `.env` seems ignored (Windows)

Variables **already set** in the shell override `python-dotenv`. In **cmd**:

```cmd
set SHEETS_SKIP=
python main.py
```

In **PowerShell**:

```powershell
Remove-Item Env:SHEETS_SKIP -ErrorAction SilentlyContinue
python main.py
```

## Run

```powershell
cd C:\Users\Dell\Documents\Assessement\project-3
.venv\Scripts\activate
python main.py
```

### Expected success output

- Logs: mock or HTTP fetch → `Normalized N rows`
- Printed JSON from **`analyze_market_data()`** (averages, spread, demand score, volatility)
- **`Authorizing gspread (TLS verify=...)`** then **`Appended N data rows`** if Sheets is enabled
- **`Pipeline finished OK.`**

Each successful run **appends** rows again (no deduplication unless you add it).

## Project layout

| File | Role |
|------|------|
| `main.py` | Entry: `fetch_products`, `fetch_product_details`, `normalize_data`, `analyze_market_data`, `append_to_google_sheets` |
| `config.py` | Loads `.env`, TLS verify parsing |
| `api_client.py` | JSON GET + retries |
| `market_service.py` | Fetch, normalize, analytics |
| `sheets_service.py` | gspread append + headers |
| `utils.py` | Logging, retries, `time.sleep` pacing |
| `data/mock_products.json` | Mock catalog when `USE_MOCK=1` |

## Google Cloud (short)

1. Create a project → enable **Google Sheets API** and **Google Drive API**.  
2. Create a **service account** → download JSON key.  
3. Share your spreadsheet with the service account email (**Editor**).  
4. Put the path in `GOOGLE_SHEETS_CREDENTIALS_PATH` and set `GOOGLE_SHEETS_SPREADSHEET_ID`.

## Sheet columns

`Product Name | SKU | Size | Last Sale | Bid | Ask | Volume | Timestamp`
