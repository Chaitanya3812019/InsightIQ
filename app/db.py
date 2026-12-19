"""Tiny MySQL helper layer.

Every function opens a connection, runs ONE parameterized query, and closes
the connection. Values are passed separately from the SQL text (the %s
placeholders), which is what protects us from SQL injection.
"""
import pymysql
from flask import current_app


def get_connection():
    cfg = current_app.config
    return pymysql.connect(
        host=cfg["DB_HOST"],
        port=cfg["DB_PORT"],
        user=cfg["DB_USER"],
        password=cfg["DB_PASSWORD"],
        database=cfg["DB_NAME"],
        charset="utf8mb4",
        ssl={"ca": cfg["DB_SSL_CA"]} if cfg["DB_SSL_CA"] else None,
        cursorclass=pymysql.cursors.DictCursor,   # rows come back as dictionaries
    )


def query_all(sql, params=None):
    """SELECT many rows -> list of dicts."""
    connection = get_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(sql, params or ())
            return cursor.fetchall()
    finally:
        connection.close()


def query_one(sql, params=None):
    """SELECT one row -> dict, or None when nothing matches."""
    connection = get_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(sql, params or ())
            return cursor.fetchone()
    finally:
        connection.close()


def execute(sql, params=None):
    """INSERT / UPDATE / DELETE. Returns the new row id (for INSERT).

    commit() saves the change; rollback() undoes it if something fails.
    This commit/rollback pair is the idea of a database TRANSACTION.
    """
    connection = get_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(sql, params or ())
            new_id = cursor.lastrowid
        connection.commit()
        return new_id
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
