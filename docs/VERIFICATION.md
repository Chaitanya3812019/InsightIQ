# Verification record

Everything below was actually executed before this project was packaged.

## Executed and passed

| Check | How it was verified | Result |
|---|---|---|
| Python imports and syntax | `python -m compileall`, `pyflakes` on app, scripts, tests | clean |
| Clean install | New virtual environment, `pip install -r requirements.txt`, then the full test suite | installed; 83 passed |
| Automated tests | `python -m pytest` (unit + end-to-end with a real MySQL-compatible server) | **83 passed** |
| SQL script | `InsightIQ_Database.sql` executed twice on an empty server | OK both times; 5 tables, 7 CASCADE foreign keys, unique email index, demo user |
| Demo login from SQL | Browser login with demo@example.com | OK |
| Database not created by Flask | Test starts the app with a non-existent DB name and checks the server | database NOT created |
| Friendly error when MySQL is down | Test with an unreachable port | HTTP 503 with a clear message |
| Registration, login, logout, session protection | Tests + browser | protected pages redirect to login after logout |
| Upload CSV/Excel, validation, cleaning, mapping | Tests + browser with the sample files | OK |
| KPI calculations | Tests compare against plain Pandas results | OK |
| Plotly dashboard, filters, EDA | Browser (Chromium): 8 KPI cards, 5 charts, filters change and reset, EDA tab | OK, no JavaScript errors |
| Forecast (Linear Regression) | Tests + visible in the browser trend chart | OK |
| AI offline fallback | Tests + browser: warning banner, insights, questions, connection test message | OK |
| AI connected path | Browser + `check_setup.py --ai` against a **simulated** OpenAI-compatible provider (right key, wrong key) | OK |
| PDF and Excel reports | Tests (file signatures) + browser downloads from analytics and reports pages; delete report | OK |
| History, saved questions, profile, password change | Tests + browser | OK |
| Live HTTP API flow | `scripts/api_smoke_test.py` against a running Gunicorn server (register, login, upload, clean, JSON APIs, 401/400 security refusals) | all passed |
| HTML structure | Test: tags balanced on every page | OK |
| Mobile layout | Browser at 390 px width: sidebar hidden, burger opens it | OK |
| Browser run totals | 28 click-through checks; 0 HTTP errors (>=400); 0 JavaScript errors | all passed |

Tests per file:

| File | Tests |
|---|---|
| tests/test_ai_flow.py | 3 |
| tests/test_ai_service.py | 8 |
| tests/test_analytics.py | 8 |
| tests/test_auth_flow.py | 9 |
| tests/test_cleaning.py | 6 |
| tests/test_column_mapper.py | 4 |
| tests/test_dashboard_flow.py | 8 |
| tests/test_database_sql.py | 6 |
| tests/test_dataset_flow.py | 6 |
| tests/test_html_structure.py | 1 |
| tests/test_pages.py | 14 |
| tests/test_reports_flow.py | 5 |
| tests/test_validators.py | 5 |

## NOT executed (and why)

| Not tested | Reason |
|---|---|
| A real **MySQL 8** server | The test machine runs MariaDB 10.11 (MySQL-compatible). The SQL uses standard MySQL 8 syntax only. |
| **MySQL Workbench** itself | A GUI. The same script was run with the command-line client. |
| **Windows 10/11 and PowerShell** | The test machine is Linux. The code uses pathlib; commands in the guides are standard PowerShell but were not run on Windows. |
| A real **Gemini / Google AI Studio** call | No API key and no internet access to Google here. The request format is OpenAI-compatible; a simulated provider verified our side. Model names change: update AI_MODEL if the provider rejects it. |
| **Postman** | Not available. The same API flow (login, CSRF, upload, clean, dashboard API, questions) was verified over real HTTP with `scripts/api_smoke_test.py`. |
| **Cloud deployment** (Render, cloud MySQL, SSL `DB_SSL_CA`) | No accounts or network access. |
| Browsers other than Chromium; Bootstrap from the CDN | In the test sandbox Bootstrap 5.3.3 was served from a local copy of the same version. |
| Very large files and many simultaneous users | Not load tested. |
