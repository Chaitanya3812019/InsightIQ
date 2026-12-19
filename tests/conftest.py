"""Shared test setup: a separate test database and a logged-in client helper."""
import re
from pathlib import Path

import pytest

import pymysql

from app import create_app
from app.db import get_connection
from config import Config

TEST_DB = "insightiq_test"
ROOT = Path(__file__).resolve().parent.parent
SAMPLE_DIR = ROOT / "sample_data"
SQL_FILE = ROOT / "database" / "InsightIQ_Database.sql"
TABLES = ["saved_queries", "reports", "analysis_history", "datasets", "users"]


def build_test_database():
    """Create the separate TEST database from the same SQL file you run in Workbench.

    Only the database name is swapped (insightiq -> insightiq_test). The real
    'insightiq' database is never touched by the tests.
    """
    script = SQL_FILE.read_text(encoding="utf-8")
    lines = [ln for ln in script.splitlines() if not ln.strip().startswith("--")]
    statements = [s.strip() for s in "\n".join(lines).split(";") if s.strip()]
    connection = pymysql.connect(host=Config.DB_HOST, port=Config.DB_PORT, user=Config.DB_USER,
                                 password=Config.DB_PASSWORD, charset="utf8mb4",
                                 ssl={"ca": Config.DB_SSL_CA} if Config.DB_SSL_CA else None)
    try:
        with connection.cursor() as cursor:
            for statement in statements:
                if statement.upper().startswith(("CREATE DATABASE", "USE ")):
                    statement = statement.replace("insightiq", TEST_DB)
                cursor.execute(statement)
        connection.commit()
    finally:
        connection.close()


@pytest.fixture(scope="session")
def app(tmp_path_factory):
    try:
        build_test_database()
    except pymysql.MySQLError as error:
        pytest.skip(f"MySQL test database is not available ({error}). See README_DATABASE.md, "
                    "section 'Running the tests'.")
    root = tmp_path_factory.mktemp("insightiq_files")
    return create_app({
        "TESTING": True,
        "DB_NAME": TEST_DB,
        "UPLOAD_FOLDER": str(root / "uploads"),
        "REPORT_FOLDER": str(root / "reports"),
        "SECRET_KEY": "test-secret",
        "AI_API_KEY": "",
        "DATE_DAYFIRST": True,
    })


@pytest.fixture()
def client(app):
    """A fresh browser-like client and an empty database for every test."""
    with app.app_context():
        connection = get_connection()
        with connection.cursor() as cursor:
            cursor.execute("SET FOREIGN_KEY_CHECKS = 0")
            for table in TABLES:
                cursor.execute(f"TRUNCATE TABLE {table}")
            cursor.execute("SET FOREIGN_KEY_CHECKS = 1")
        connection.commit()
        connection.close()
    return app.test_client()


def get_token(client):
    html = client.get("/login").get_data(as_text=True)
    return re.search(r'name="csrf-token" content="([^"]+)"', html).group(1)


def post(client, url, data=None, **kwargs):
    """POST with a valid CSRF token (what a real browser form does)."""
    data = dict(data or {})
    data["csrf_token"] = get_token(client)
    return client.post(url, data=data, **kwargs)


def register_and_login(client, email="amit@example.com", password="Passw0rd123"):
    post(client, "/register", {"full_name": "Amit Kumar", "email": email,
                               "password": password, "confirm_password": password})
    return post(client, "/login", {"email": email, "password": password})


def upload_sample(client, filename="sales_sample_dirty.csv"):
    """Upload a file from sample_data/ and return the new dataset id."""
    with open(SAMPLE_DIR / filename, "rb") as handle:
        response = post(client, "/datasets/upload", {"file": (handle, filename)},
                        content_type="multipart/form-data")
    assert response.status_code == 302, response.get_data(as_text=True)[:300]
    return int(re.search(r"/datasets/(\d+)", response.headers["Location"]).group(1))
