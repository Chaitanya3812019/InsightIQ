"""Small helpers shared by many routes."""
import json
import math
import secrets
from datetime import date, datetime
from functools import wraps
from pathlib import Path

import numpy as np
import pandas as pd
from flask import abort, current_app, flash, redirect, request, session, url_for

from app.db import execute, query_one


# ---------------------------------------------------------------- login ----
def login_required(view):
    """Decorator: send anonymous visitors to the login page."""

    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            if request.path.startswith("/api/"):
                abort(401)
            flash("Please log in to continue.", "warning")
            return redirect(url_for("auth.login", next=request.path))
        return view(*args, **kwargs)

    return wrapped


# ----------------------------------------------------------------- CSRF ----
def get_csrf_token():
    """One random token per session. Forms send it back; we compare."""
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_hex(16)
    return session["_csrf"]


def csrf_is_valid():
    sent = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token") or ""
    expected = session.get("_csrf", "")
    return bool(expected) and secrets.compare_digest(sent, expected)


# ----------------------------------------------------------------- JSON ----
def to_jsonable(value):
    """Convert numpy / pandas values to plain Python so JSON accepts them.

    NaN and infinity are not valid JSON, so they become None (null).
    """
    if isinstance(value, dict):
        return {str(k): to_jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [to_jsonable(v) for v in value]
    if isinstance(value, np.ndarray):
        return [to_jsonable(v) for v in value.tolist()]
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating, float)):
        number = float(value)
        return None if (math.isnan(number) or math.isinf(number)) else number
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, (pd.Timestamp, datetime, date)):
        return value.isoformat()[:10]
    if value is pd.NaT:
        return None
    return value


def json_load(value, default=None):
    """MySQL JSON columns come back as text. Turn them into Python objects."""
    if value is None or value == "":
        return default
    if isinstance(value, (dict, list)):
        return value
    if isinstance(value, bytes):
        value = value.decode("utf-8")
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return default


# ------------------------------------------------------------- datasets ----
def get_owned_dataset(dataset_id):
    """Return the dataset row ONLY if it belongs to the logged-in user.

    Using user_id in the WHERE clause means one user can never open
    another user's data by guessing ids in the URL.
    """
    row = query_one(
        "SELECT * FROM datasets WHERE id = %s AND user_id = %s",
        (dataset_id, session["user_id"]),
    )
    if row is None:
        abort(404)
    row["column_map"] = json_load(row["column_map"], {})
    row["cleaning_log"] = json_load(row["cleaning_log"], None)
    return row


def user_folder(root_key, user_id):
    """uploads/<user_id>/ or reports/<user_id>/ (created if missing)."""
    folder = Path(current_app.config[root_key]) / str(user_id)
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def log_history(user_id, dataset_id, analysis_type, title, summary=None):
    """Write one row to analysis_history."""
    execute(
        "INSERT INTO analysis_history (user_id, dataset_id, analysis_type, title, summary) "
        "VALUES (%s, %s, %s, %s, %s)",
        (
            user_id,
            dataset_id,
            analysis_type,
            title[:200],
            json.dumps(to_jsonable(summary)) if summary is not None else None,
        ),
    )


def set_active_dataset(dataset_id):
    """Remember the dataset the user is working on (the sidebar shows its pages)."""
    session["active_dataset_id"] = dataset_id


def describe_history(row):
    """One readable sentence for an analysis_history row."""
    s = json_load(row["summary"], {}) or {}
    kind = row["analysis_type"]
    if kind == "upload":
        return f"{s.get('rows', '?')} rows, {s.get('columns', '?')} columns"
    if kind == "cleaning":
        return (f"{s.get('rows_before', '?')} -> {s.get('rows_after', '?')} rows, "
                f"{s.get('duplicates_removed', 0)} duplicates removed")
    if kind == "kpi_snapshot":
        filters = ", ".join(f"{k}={v}" for k, v in (s.get("filters") or {}).items())
        return (f"Revenue {s.get('total_revenue')}, profit {s.get('total_profit')}, "
                f"orders {s.get('total_orders')}" + (f" | filters: {filters}" if filters else ""))
    if kind == "ai_insight":
        return f"{s.get('insight_count', 0)} insights ({s.get('source', '')})"
    if kind == "report":
        return s.get("file", "")
    return ""
