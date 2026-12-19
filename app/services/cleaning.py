"""Data quality report and data cleaning with Pandas.

quality_report(df)       -> looks at the data, changes nothing.
clean_dataframe(df, map) -> returns a cleaned copy plus a log of what changed.
"""
import warnings

import numpy as np
import pandas as pd
from pandas.api import types as pdt

# Text that really means "no value".
MISSING_WORDS = {"", "na", "n/a", "nan", "null", "none", "-", "--", "?",
                 "missing", "not available"}
MONTH_NAMES = r"(?i)\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b"
NUMERIC_FIELDS = ["quantity", "unit_price", "revenue", "profit"]
ID_FIELDS = ["order_id", "customer"]
CASE_FIELDS = ["product", "category", "region"]


# ------------------------------------------------------------ small tools ----
def is_text_column(series):
    """True for columns that hold text (works for old and new Pandas)."""
    return not (
        pdt.is_numeric_dtype(series)
        or pdt.is_datetime64_any_dtype(series)
        or pdt.is_bool_dtype(series)
    )


def text_to_numeric(series):
    """'Rs 1,299' -> 1299.0   (anything that is not a number -> NaN)."""
    text = series.astype("string").str.replace(r"[₹$€£,\s]", "", regex=True)
    values = text.to_numpy(dtype=object, na_value=np.nan)
    return pd.to_numeric(pd.Series(values, index=series.index), errors="coerce").astype(
        "float64"
    )


def text_to_datetime(series, dayfirst=False):
    """Turn text such as '2024-03-05' or '05/03/2024' into real dates.

    Year-first text (2024-03-05) is always read as year-month-day. The
    dayfirst setting only applies to the other styles (05/03/2024).
    """
    if pdt.is_datetime64_any_dtype(series):
        return series
    text = series.astype("string")
    is_iso = text.str.match(r"^\s*\d{4}[-/.]\d{1,2}[-/.]\d{1,2}").fillna(False)
    iso_mask = is_iso.to_numpy(dtype=bool)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        iso_dates = pd.to_datetime(series.where(iso_mask), errors="coerce",
                                   format="mixed", dayfirst=False)
        other_dates = pd.to_datetime(series.where(~iso_mask), errors="coerce",
                                     format="mixed", dayfirst=dayfirst)
    return iso_dates.fillna(other_dates)


def looks_like_date(series, dayfirst=False):
    """True when most text values look like dates and can be parsed as dates."""
    sample = series.dropna().astype(str).head(300)
    if sample.empty:
        return False
    shaped = sample.str.contains(r"\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}", regex=True) | \
        sample.str.contains(MONTH_NAMES, regex=True)
    if shaped.mean() < 0.8:
        return False
    return text_to_datetime(sample[shaped], dayfirst).notna().mean() >= 0.8


def standardize_missing(df):
    """Trim spaces in text columns and turn 'N/A', '', '-' ... into real missing values."""
    result = df.copy()
    for column in result.columns:
        if is_text_column(result[column]):
            text = result[column].astype("string").str.strip()
            text = text.str.replace(r"\s+", " ", regex=True)
            result[column] = text.mask(text.str.lower().isin(MISSING_WORDS))
    return result


def unify_case(series):
    """'electronics', 'Electronics ' and 'ELECTRONICS' -> the most common spelling."""
    key = series.str.lower()
    best = series.groupby(key).agg(lambda values: values.value_counts().index[0])
    return key.map(best).astype("string").where(series.notna())


def ids_to_text(series):
    """1001.0 -> '1001'. IDs are labels, not numbers, so we keep them as text."""
    if pdt.is_numeric_dtype(series):
        def convert(value):
            if pd.isna(value):
                return pd.NA
            return str(int(value)) if float(value).is_integer() else str(value)
        return series.map(convert).astype("string")
    return series.astype("string")


# --------------------------------------------------------- quality report ----
def quality_report(df, column_map=None, dayfirst=False):
    """Describe the problems in a DataFrame. Nothing is changed."""
    column_map = column_map or {}
    data = standardize_missing(df)
    rows, columns = data.shape

    # 1. Missing values per column
    missing_counts = data.isna().sum()
    missing = [
        {"column": name, "missing": int(count), "percent": round(count / rows * 100, 1)}
        for name, count in missing_counts.items() if count > 0
    ]
    missing.sort(key=lambda item: item["missing"], reverse=True)
    total_missing = int(missing_counts.sum())

    # 2. Duplicate rows (second and later copies)
    duplicate_rows = int(data.duplicated().sum())

    # 3. Column types and examples
    dtypes = []
    for name in data.columns:
        non_null = data[name].dropna()
        dtypes.append({
            "column": name,
            "dtype": str(data[name].dtype),
            "unique": int(non_null.nunique()),
            "example": str(non_null.iloc[0]) if len(non_null) else "",
        })

    # 4. Type problems
    issues = []
    for name in data.columns:
        series = data[name]
        if not is_text_column(series):
            continue
        non_null = series.dropna()
        if non_null.empty:
            continue
        numeric = text_to_numeric(non_null)
        if numeric.notna().mean() >= 0.8 and name not in [column_map.get(f) for f in ID_FIELDS]:
            bad = int(numeric.isna().sum())
            issues.append({
                "column": name,
                "problem": "Numbers stored as text",
                "detail": f"{bad} value(s) cannot be read as numbers" if bad
                          else "values like '1,200' will be converted to numbers",
            })
        elif looks_like_date(non_null, dayfirst):
            bad = int(text_to_datetime(non_null, dayfirst).isna().sum())
            issues.append({
                "column": name,
                "problem": "Dates stored as text",
                "detail": f"{bad} value(s) are not valid dates" if bad
                          else "will be converted to real dates",
            })
        elif name in [column_map.get(f) for f in CASE_FIELDS]:
            text = non_null.astype(str)
            if text.nunique() != text.str.lower().nunique():
                issues.append({
                    "column": name,
                    "problem": "Inconsistent capitalisation",
                    "detail": "the same label is written in different ways",
                })

    # 5. Mapped date column that has unreadable dates even though it is text
    date_column = column_map.get("date")
    if date_column in data.columns and is_text_column(data[date_column]):
        parsed = text_to_datetime(data[date_column], dayfirst)
        bad = int((parsed.isna() & data[date_column].notna()).sum())
        if bad and not any(i["column"] == date_column for i in issues):
            issues.append({"column": date_column, "problem": "Invalid dates",
                           "detail": f"{bad} value(s) are not valid dates"})

    # 6. Negative numbers in money / quantity columns
    for field in ["quantity", "unit_price", "revenue"]:
        column = column_map.get(field)
        if column in data.columns:
            values = text_to_numeric(data[column]) if is_text_column(data[column]) \
                else data[column]
            negatives = int((values < 0).sum())
            if negatives:
                issues.append({"column": column, "problem": "Negative values",
                               "detail": f"{negatives} negative value(s) (returns or errors?)"})

    # Simple 0-100 score: fewer problems = higher score
    missing_pct = total_missing / max(rows * columns, 1) * 100
    duplicate_pct = duplicate_rows / max(rows, 1) * 100
    score = 100 - missing_pct * 2 - duplicate_pct * 2 - len(issues) * 3
    score = int(max(0, min(100, round(score))))

    return {
        "rows": int(rows),
        "columns": int(columns),
        "total_missing_cells": total_missing,
        "missing": missing,
        "duplicate_rows": duplicate_rows,
        "dtypes": dtypes,
        "type_issues": issues,
        "score": score,
    }


# --------------------------------------------------------------- cleaning ----
def clean_dataframe(df, column_map, dayfirst=False):
    """Return (clean_df, log, summary).  The input DataFrame is not modified."""
    log = []
    rows_before = len(df)

    # Step 1 - remove completely empty rows and columns
    data = df.dropna(how="all").dropna(axis=1, how="all")
    removed_empty = rows_before - len(data)
    if removed_empty:
        log.append({"step": "Removed empty rows", "detail": f"{removed_empty} row(s)"})

    # Step 2 - trim spaces and turn placeholders like N/A into missing values
    data = standardize_missing(data)
    log.append({"step": "Trimmed spaces and standardised missing values",
                "detail": "text columns"})

    # Step 3 - fix data types
    id_columns = [column_map.get(f) for f in ID_FIELDS]
    converted = []
    for name in list(data.columns):
        if name in id_columns or not is_text_column(data[name]):
            continue
        non_null = data[name].dropna()
        if non_null.empty:
            continue
        if text_to_numeric(non_null).notna().mean() >= 0.8:
            data[name] = text_to_numeric(data[name])
            converted.append(f"{name} -> number")
        elif looks_like_date(non_null, dayfirst):
            data[name] = text_to_datetime(data[name], dayfirst)
            converted.append(f"{name} -> date")

    date_column = column_map.get("date")
    if date_column in data.columns and not pdt.is_datetime64_any_dtype(data[date_column]):
        data[date_column] = text_to_datetime(data[date_column], dayfirst)
        converted.append(f"{date_column} -> date")
    for field in NUMERIC_FIELDS:
        column = column_map.get(field)
        if column in data.columns and is_text_column(data[column]):
            data[column] = text_to_numeric(data[column])
            converted.append(f"{column} -> number")
    for column in id_columns:
        if column in data.columns:
            data[column] = ids_to_text(data[column])
    if converted:
        log.append({"step": "Converted data types", "detail": ", ".join(converted)})

    # Step 4 - make capitalisation consistent for product / category / region
    unified = []
    for field in CASE_FIELDS:
        column = column_map.get(field)
        if column in data.columns and data[column].nunique() <= 5000:
            before = data[column].nunique()
            data[column] = unify_case(data[column].astype("string"))
            if data[column].nunique() < before:
                unified.append(column)
    if unified:
        log.append({"step": "Unified capitalisation", "detail": ", ".join(unified)})

    # Step 5 - remove duplicate rows (keep the first copy)
    duplicates = int(data.duplicated().sum())
    if duplicates:
        data = data.drop_duplicates()
    log.append({"step": "Removed duplicate rows", "detail": f"{duplicates} row(s)"})

    # Step 6 - rows missing the date or revenue cannot be analysed: drop them
    critical = [column_map.get("date"), column_map.get("revenue")]
    critical = [c for c in critical if c in data.columns]
    dropped_critical = 0
    if critical:
        before = len(data)
        data = data.dropna(subset=critical)
        dropped_critical = before - len(data)
    log.append({"step": "Dropped rows with missing date/revenue",
                "detail": f"{dropped_critical} row(s)"})

    # Step 7 - fill the remaining missing values
    filled = {}
    for name in data.columns:
        missing_count = int(data[name].isna().sum())
        if missing_count == 0:
            continue
        if pdt.is_numeric_dtype(data[name]) and not pdt.is_bool_dtype(data[name]):
            non_null = data[name].dropna()
            if non_null.empty:
                continue
            median = float(non_null.median())
            if (non_null % 1 == 0).all():
                median = round(median)
            data[name] = data[name].fillna(median)
            filled[name] = f"{missing_count} filled with median ({median:g})"
        elif is_text_column(data[name]):
            data[name] = data[name].fillna("Unknown")
            filled[name] = f"{missing_count} filled with 'Unknown'"
    for name, text in filled.items():
        log.append({"step": f"Filled missing values in '{name}'", "detail": text})

    data = data.reset_index(drop=True)
    summary = {
        "rows_before": int(rows_before),
        "rows_after": int(len(data)),
        "duplicates_removed": duplicates,
        "rows_dropped_missing_critical": int(dropped_critical),
        "columns_with_filled_values": len(filled),
    }
    return data, log, summary
