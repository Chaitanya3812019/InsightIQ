# InsightIQ - AI-Powered Business Intelligence & Data Analytics Platform

Upload a CSV or Excel sales file. InsightIQ validates it, reports data-quality problems, cleans it,
calculates business KPIs, draws an interactive dashboard, forecasts the next three months, answers
questions with an AI assistant (offline fallback included) and exports PDF/Excel reports.

**Stack:** Flask, MySQL 8, Pandas, NumPy, scikit-learn, Plotly, Matplotlib, ReportLab, OpenPyXL,
Bootstrap 5, Jinja2, pytest.

## Quick start (Windows, PowerShell in VS Code)

### Day 1 - Install tools and project packages
1. Install **Python 3.11-3.13** (python.org, tick *Add python.exe to PATH*), **VS Code**,
   **MySQL Server 8 + MySQL Workbench** (dev.mysql.com/downloads/installer).
2. Unzip the project, open the folder in VS Code and open a terminal (Ctrl + `).
3. ```powershell
   python -m venv venv
   venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
   (If activation is blocked: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.)

### Day 2 - Create the database (MySQL Workbench, not Python)
Open `database\InsightIQ_Database.sql` in Workbench and execute it. Full steps:
`database\README_DATABASE.md`.

### Day 3 - Configure
```powershell
copy .env.example .env
```
Edit `.env`: `SECRET_KEY`, `DB_USER`, `DB_PASSWORD` (and optionally the AI settings). Then check:
```powershell
python scripts/check_setup.py
```

### Day 4 - Run
```powershell
python run.py
```
Open http://127.0.0.1:5000. Log in with the demo account `demo@example.com` / `Demo@12345`
(created by the SQL file) or register your own. Test files are in `sample_data\`
(regenerate with `python sample_data/generate_sample_data.py`).

### Day 5 - Optional AI assistant
Add `AI_API_KEY` (Google AI Studio) to `.env`, restart, then `python scripts/check_setup.py --ai`.
Without a key everything works; the assistant uses its built-in offline analyst.

### Day 6 - Tests
```powershell
python -m pytest
```

Detailed guides: `InsightIQ_Setup_Guide.pdf` and `InsightIQ_Configuration_Checklist.pdf`.

## Pages

| Page | URL |
|---|---|
| Dashboard (overview, live KPIs) | `/dashboard` |
| My datasets / Upload | `/datasets`, `/datasets/upload` |
| Data quality & cleaning (+ column mapping) | `/datasets/<id>/quality` |
| Analytics (KPIs, charts, filters, EDA, forecast) | `/datasets/<id>/analytics` |
| AI business assistant | `/datasets/<id>/assistant` |
| Reports (PDF / Excel) | `/reports` |
| Analysis history + saved questions | `/history` |
| Profile / change password / logout | `/profile` |

## Project structure

```
InsightIQ/
  run.py  config.py  requirements.txt  .env.example  .gitignore  Procfile  pytest.ini
  database/   InsightIQ_Database.sql  README_DATABASE.md
  scripts/    check_setup.py
  app/        __init__.py  db.py  utils.py
    routes/     main  auth  datasets  analysis  ai  reports
    services/   validators data_loader column_mapper cleaning dataset_service
                analytics charts ai_service report_service
    templates/  base.html + pages    static/css  static/js
  sample_data/  uploads/  reports/  tests/  docs/
```

## Security summary
Salted password hashes, parameterized SQL, CSRF tokens on every POST, HttpOnly/SameSite session
cookies, per-user data isolation (404 for other users' data), upload allow-list + parse check +
size limit + random file names, no secrets in code, AI receives only verified summary numbers and
its output is never executed.
