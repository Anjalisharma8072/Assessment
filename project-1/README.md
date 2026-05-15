# Project 1 — RuPay “Ask Me” chatbot (Selenium)

Automates the RuPay site chat widget: scroll, nested iframes, click **Ask Me**, send a message, screenshot. Uses **Selenium** + **WebDriverWait** (no `time.sleep()` in the script logic).

## Prerequisites

- **Python 3.10+**
- **Google Chrome** installed
- Internet access to `https://www.rupay.co.in/`

## Setup

1. Open a terminal in this folder:

   ```powershell
   cd C:\Users\Dell\Documents\Assessement\project-1
   ```

2. (Recommended) Create a virtual environment:

   ```powershell
   python -m venv .venv
   .venv\Scripts\activate
   ```

3. Install dependencies:

   ```powershell
   pip install -r requirements.txt
   ```

### If ChromeDriver download fails (SSL / corporate proxy)

`webdriver-manager` downloads metadata from Google. If you see certificate or “offline” errors:

- **Temporary workaround (PowerShell, same session before run):**

  ```powershell
  $env:WDM_SSL_VERIFY="0"
  python rupay_chatbot_automation.py
  ```

- **Better long-term:** install your organization’s root CA so Python trusts HTTPS, or use a network without SSL inspection.

The script also falls back to **Selenium’s built-in driver resolution** if `ChromeDriverManager` still fails after the retry above.

## Run

From `project-1` (with venv activated if you use one):

```powershell
python rupay_chatbot_automation.py
```

### Outputs

- **`chatbot_success.png`** — saved in the **current working directory** (usually this folder if you `cd` here first).
- **`chatbot_failure.png`** — written if the run errors (best effort).

### Expected console lines (high level)

You should see progress such as: Opening RuPay → Page loaded → Scrolling… → Found iframe / Switched… → Clicked Ask Me → Message sent → Screenshot saved → Automation completed.

## Notes

- The live RuPay page and chat embed can change; you may need to adjust locators in `rupay_chatbot_automation.py` if the widget moves.
- Use automation only in line with RuPay’s terms and applicable laws.

## Project files

| File | Purpose |
|------|--------|
| `rupay_chatbot_automation.py` | Full automation script |
| `requirements.txt` | `selenium`, `webdriver-manager`, `requests` |
