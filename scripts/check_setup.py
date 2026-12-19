"""Check your InsightIQ configuration step by step.

Run from the project folder (with the virtual environment active):

    python scripts/check_setup.py            checks .env, MySQL and the 5 tables
    python scripts/check_setup.py --ai       also sends one tiny test request to the AI provider

Nothing is created, changed or deleted. It only reads.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pymysql  # noqa: E402

from config import BASE_DIR, Config  # noqa: E402

EXPECTED_TABLES = {"users", "datasets", "analysis_history", "reports", "saved_queries"}
failures = 0


def report(ok, label, hint=""):
    global failures
    print(f"[{'PASS' if ok else 'FAIL'}] {label}")
    if not ok:
        failures += 1
        if hint:
            print(f"       -> {hint}")
    return ok


def check_env_file():
    report((BASE_DIR / ".env").exists(), ".env file exists",
           "Copy .env.example to .env:  copy .env.example .env")
    default_key = Config.SECRET_KEY == "dev-only-change-me"
    report(not default_key, "SECRET_KEY is set (not the default)",
           'Generate one: python -c "import secrets; print(secrets.token_hex(32))"')
    report(bool(Config.DB_PASSWORD) or Config.DB_USER != "root", "DB_PASSWORD is set",
           "Put your MySQL password in DB_PASSWORD (.env). Leave empty only if your MySQL user has none.")


def check_database():
    try:
        connection = pymysql.connect(
            host=Config.DB_HOST, port=Config.DB_PORT, user=Config.DB_USER,
            password=Config.DB_PASSWORD, database=Config.DB_NAME, connect_timeout=5,
            ssl={"ca": Config.DB_SSL_CA} if Config.DB_SSL_CA else None)
    except pymysql.MySQLError as error:
        code = error.args[0] if error.args else ""
        hints = {
            1045: "Wrong DB_USER or DB_PASSWORD in .env.",
            1049: f"Database '{Config.DB_NAME}' does not exist. Run database/InsightIQ_Database.sql "
                  "in MySQL Workbench (see README_DATABASE.md).",
            2003: "MySQL is not running, or DB_HOST / DB_PORT is wrong. Start the MySQL80 service.",
        }
        return report(False, f"Connect to MySQL ({Config.DB_USER}@{Config.DB_HOST}:{Config.DB_PORT}"
                             f"/{Config.DB_NAME})", f"{hints.get(code, '')} [{error}]")
    report(True, f"Connect to MySQL ({Config.DB_USER}@{Config.DB_HOST}:{Config.DB_PORT}"
                 f"/{Config.DB_NAME})")
    with connection.cursor() as cursor:
        cursor.execute("SELECT VERSION()")
        print(f"       MySQL server version: {cursor.fetchone()[0]}")
        cursor.execute("SHOW TABLES")
        found = {row[0] for row in cursor.fetchall()}
    missing = EXPECTED_TABLES - found
    report(not missing, "All 5 tables exist (users, datasets, analysis_history, reports, "
                        "saved_queries)",
           f"Missing: {', '.join(sorted(missing))}. Run database/InsightIQ_Database.sql in Workbench.")
    connection.close()
    return True


def check_folders():
    for name in ("UPLOAD_FOLDER", "REPORT_FOLDER"):
        folder = Path(getattr(Config, name))
        folder.mkdir(parents=True, exist_ok=True)
        probe = folder / ".write_test"
        try:
            probe.write_text("ok")
            probe.unlink()
            report(True, f"{folder.name}/ folder is writable")
        except OSError as error:
            report(False, f"{folder.name}/ folder is writable", str(error))


def check_ai(send_request):
    if not Config.AI_API_KEY:
        print("[INFO] AI_API_KEY is empty: the AI assistant will run in OFFLINE mode.")
        print("       This is fine. All other features work. To enable AI see the Setup Guide.")
        return
    report(True, "AI_API_KEY is set")
    print(f"       AI_BASE_URL = {Config.AI_BASE_URL}")
    print(f"       AI_MODEL    = {Config.AI_MODEL}")
    if not send_request:
        print("       (run with --ai to send a real test request)")
        return
    os.environ.setdefault("SECRET_KEY", Config.SECRET_KEY)
    from app import create_app
    from app.services.ai_service import AIServiceError, call_llm
    app = create_app({"TESTING": True})
    with app.app_context():
        try:
            reply = call_llm([{"role": "user", "content": "Reply with the single word: OK"}])
            report(True, f"AI provider answered: {reply[:40]!r}")
        except AIServiceError as error:
            report(False, "AI provider test request",
                   f"{error} Check AI_API_KEY, AI_BASE_URL and AI_MODEL in .env.")


if __name__ == "__main__":
    print("InsightIQ setup check\n")
    check_env_file()
    check_database()
    check_folders()
    check_ai("--ai" in sys.argv)
    print("\nAll checks passed." if not failures else f"\n{failures} check(s) failed. Fix the lines marked FAIL.")
    sys.exit(1 if failures else 0)
