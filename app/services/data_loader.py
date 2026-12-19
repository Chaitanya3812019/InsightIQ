"""Saving uploaded files and reading them into Pandas DataFrames."""
import re
import uuid
from pathlib import Path

import pandas as pd
from werkzeug.utils import secure_filename


def get_extension(filename):
    """'Sales 2024.CSV' -> 'csv'   (empty string when there is no extension)."""
    return Path(filename or "").suffix.lower().lstrip(".")


def save_upload(file_storage, folder, allowed_extensions):
    """Save an uploaded file under a random name.

    We NEVER use the user's file name on disk: a random uuid name cannot
    contain '../' tricks and two users can never overwrite each other.
    Returns (stored_filename, extension, size_in_bytes, display_name).
    """
    extension = get_extension(file_storage.filename)
    if extension not in allowed_extensions:
        allowed = ", ".join(sorted(allowed_extensions))
        raise ValueError(f"Only these file types are allowed: {allowed}.")

    display_name = secure_filename(file_storage.filename) or f"dataset.{extension}"
    stored_name = f"{uuid.uuid4().hex}.{extension}"
    path = Path(folder) / stored_name
    file_storage.save(path)
    return stored_name, extension, path.stat().st_size, display_name


def normalize_columns(df):
    """'Order Date ' -> 'order_date'. Duplicate names get _2, _3 ..."""
    seen = {}
    new_names = []
    for position, column in enumerate(df.columns, start=1):
        name = re.sub(r"[^0-9a-zA-Z]+", "_", str(column).strip()).strip("_").lower()
        if not name:
            name = f"column_{position}"
        if name in seen:
            seen[name] += 1
            name = f"{name}_{seen[name]}"
        else:
            seen[name] = 1
        new_names.append(name)
    renamed = df.copy()
    renamed.columns = new_names
    return renamed


def read_dataset(path, file_type):
    """Read a CSV or Excel file and return a DataFrame with tidy column names."""
    if file_type == "csv":
        try:
            df = pd.read_csv(path, encoding="utf-8-sig")
        except UnicodeDecodeError:
            df = pd.read_csv(path, encoding="latin-1")
    elif file_type == "xlsx":
        df = pd.read_excel(path, engine="openpyxl")
    else:
        raise ValueError("Unsupported file type.")
    return normalize_columns(df)


def validate_dataframe(df, max_rows):
    """Return a list of problems that make the file unusable (empty = OK)."""
    problems = []
    if df.shape[0] == 0:
        problems.append("The file has no data rows.")
    if df.shape[1] < 2:
        problems.append("The file needs at least 2 columns. Is it a comma-separated file?")
    if df.shape[0] > max_rows:
        problems.append(f"The file has more than {max_rows:,} rows, which is too large.")
    return problems
