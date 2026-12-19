"""The standalone SQL file (the one you run in MySQL Workbench)."""
import re

import pymysql

from tests.conftest import SQL_FILE, TEST_DB, build_test_database
from config import Config


def test_sql_file_has_no_destructive_statements():
    code = "\n".join(line for line in SQL_FILE.read_text().splitlines()
                     if not line.strip().startswith("--"))
    assert not re.search(r"\b(DROP|TRUNCATE|DELETE\s+FROM)\b", code, re.I)


def test_sql_file_creates_database_use_and_five_tables():
    code = SQL_FILE.read_text()
    assert "CREATE DATABASE IF NOT EXISTS insightiq" in code
    assert re.search(r"^USE insightiq;", code, re.M)
    tables = re.findall(r"CREATE TABLE IF NOT EXISTS (\w+)", code)
    assert tables == ["users", "datasets", "analysis_history", "reports", "saved_queries"]


def test_script_can_run_twice_and_constraints_exist(app):
    build_test_database()                       # second run must not fail
    connection = pymysql.connect(host=Config.DB_HOST, port=Config.DB_PORT, user=Config.DB_USER,
                                 password=Config.DB_PASSWORD, database=TEST_DB)
    with connection.cursor() as cursor:
        cursor.execute("SHOW TABLES")
        assert {row[0] for row in cursor.fetchall()} == {
            "users", "datasets", "analysis_history", "reports", "saved_queries"}
        cursor.execute("SELECT COUNT(*) FROM information_schema.referential_constraints "
                       "WHERE constraint_schema = %s AND delete_rule = 'CASCADE'", (TEST_DB,))
        assert cursor.fetchone()[0] == 7
        cursor.execute("SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema = %s "
                       "AND table_name = 'users' AND index_name = 'uq_users_email' "
                       "AND non_unique = 0", (TEST_DB,))
        assert cursor.fetchone()[0] == 1
    connection.close()


def test_demo_user_in_sql_can_log_in(app, client):
    """The sample user shipped in the SQL file works (email demo@example.com)."""
    build_test_database()
    from tests.conftest import get_token
    response = client.post("/login", data={"email": "demo@example.com",
                                           "password": "Demo@12345",
                                           "csrf_token": get_token(client)})
    assert response.status_code == 302 and response.headers["Location"].endswith("/dashboard")


def test_app_start_never_creates_or_changes_a_database():
    """Starting Flask must not create the database: only the SQL file does that."""
    from app import create_app
    app = create_app({"TESTING": True, "DB_NAME": "iq_should_not_exist_db"})
    assert app.test_client().get("/").status_code == 200       # landing page needs no database
    connection = pymysql.connect(host=Config.DB_HOST, port=Config.DB_PORT, user=Config.DB_USER,
                                 password=Config.DB_PASSWORD)
    with connection.cursor() as cursor:
        cursor.execute("SHOW DATABASES LIKE 'iq_should_not_exist_db'")
        assert cursor.fetchone() is None
    connection.close()


def test_unreachable_database_gives_a_friendly_message():
    from app import create_app
    from tests.conftest import get_token
    app = create_app({"TESTING": True, "DB_PORT": 1})           # nothing listens on port 1
    client = app.test_client()
    response = client.post("/login", data={"email": "a@b.com", "password": "x",
                                           "csrf_token": get_token(client)})
    assert response.status_code == 503
    assert b"could not connect to MySQL" in response.data and b".env" in response.data
