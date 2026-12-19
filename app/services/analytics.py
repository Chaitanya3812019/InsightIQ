"""Business KPIs and exploratory data analysis (EDA) with Pandas and NumPy.

Everything the dashboard and the AI assistant say about numbers is calculated
HERE, in plain Python. The AI is only allowed to explain these results.
"""
import numpy as np
import pandas as pd
from pandas.api import types as pdt
from sklearn.linear_model import LinearRegression

NUMERIC_FIELDS = ["quantity", "unit_price", "revenue", "profit"]
TEXT_FIELDS = ["order_id", "product", "category", "region", "customer"]


# ------------------------------------------------- 1. standard DataFrame ----
def build_standard_frame(df, column_map):
    """Copy the mapped columns into a DataFrame with fixed names.

    Whatever the user's columns are called ("Sales", "Amount" ...), the rest
    of the code can now rely on: date, revenue, profit, product, category ...
    """
    std = pd.DataFrame(index=df.index)
    for field in ["date"] + NUMERIC_FIELDS + TEXT_FIELDS:
        column = column_map.get(field)
        if column and column in df.columns:
            std[field] = df[column]

    if "date" not in std.columns:
        raise ValueError("No date column is mapped.")

    std["date"] = pd.to_datetime(std["date"], errors="coerce")
    for field in NUMERIC_FIELDS:
        if field in std.columns:
            std[field] = pd.to_numeric(std[field], errors="coerce")
    if "revenue" not in std.columns:
        if "quantity" in std.columns and "unit_price" in std.columns:
            std["revenue"] = std["quantity"] * std["unit_price"]
        else:
            raise ValueError("Map a revenue column, or both quantity and unit price.")
    for field in TEXT_FIELDS:
        if field in std.columns:
            std[field] = std[field].astype(str)

    std = std.dropna(subset=["date", "revenue"]).reset_index(drop=True)
    return std


def apply_filters(std, start=None, end=None, category=None, region=None):
    """Return only the rows that match the dashboard filters."""
    result = std
    start_date = pd.to_datetime(start, errors="coerce") if start else pd.NaT
    end_date = pd.to_datetime(end, errors="coerce") if end else pd.NaT
    if pd.notna(start_date):
        result = result[result["date"] >= start_date]
    if pd.notna(end_date):
        result = result[result["date"] <= end_date]
    if category and category != "All" and "category" in result.columns:
        result = result[result["category"] == category]
    if region and region != "All" and "region" in result.columns:
        result = result[result["region"] == region]
    return result


def filter_options(std):
    """Values used to fill the filter drop-downs."""
    return {
        "categories": sorted(std["category"].unique().tolist()) if "category" in std else [],
        "regions": sorted(std["region"].unique().tolist()) if "region" in std else [],
        "date_min": std["date"].min().strftime("%Y-%m-%d") if len(std) else None,
        "date_max": std["date"].max().strftime("%Y-%m-%d") if len(std) else None,
    }


# ------------------------------------------------------------ 2. helpers ----
def _money(value):
    return round(float(value), 2)


def _pct(value):
    """Percent with 1 decimal. NaN / infinity -> None."""
    if value is None or not np.isfinite(value):
        return None
    return round(float(value), 1)


def group_summary(std, field, top_n=5, sort_by="revenue"):
    """Revenue (and units / profit) per product, category or region."""
    if field not in std.columns or std.empty:
        return []
    aggregations = {"revenue": ("revenue", "sum")}
    if "quantity" in std.columns:
        aggregations["units"] = ("quantity", "sum")
    if "profit" in std.columns:
        aggregations["profit"] = ("profit", "sum")
    if sort_by not in aggregations:
        sort_by = "revenue"

    table = std.groupby(field).agg(**aggregations).sort_values(sort_by, ascending=False)
    total_revenue = std["revenue"].sum()
    records = []
    for name, row in table.head(top_n).iterrows():
        record = {"name": str(name), "revenue": _money(row["revenue"]),
                  "share_pct": _pct(row["revenue"] / total_revenue * 100)
                  if total_revenue else None}
        if "units" in row:
            record["units"] = int(round(row["units"]))
        if "profit" in row:
            record["profit"] = _money(row["profit"])
        records.append(record)
    return records


def monthly_table(std):
    """One row per month: revenue, profit, orders and growth % vs last month."""
    if std.empty:
        return pd.DataFrame(columns=["revenue", "orders", "growth_pct"])
    grouped = std.groupby(std["date"].dt.to_period("M"))
    table = pd.DataFrame({"revenue": grouped["revenue"].sum()})
    if "profit" in std.columns:
        table["profit"] = grouped["profit"].sum()
    if "order_id" in std.columns:
        table["orders"] = grouped["order_id"].nunique()
    else:
        table["orders"] = grouped.size()
    table = table.sort_index()
    growth = table["revenue"].pct_change() * 100
    table["growth_pct"] = growth.replace([np.inf, -np.inf], np.nan)
    return table


# ------------------------------------------------------------ 3. the KPIs ----
def empty_kpis():
    return {
        "total_revenue": 0.0, "total_profit": None, "total_orders": 0,
        "average_order_value": 0.0, "profit_margin_pct": None, "total_units": None,
        "unique_customers": None, "date_start": None, "date_end": None,
        "latest_month": None, "latest_month_revenue": None, "latest_month_complete": None,
        "mom_growth_pct": None, "overall_growth_pct": None,
        "best_month": None, "worst_month": None,
        "top_products": [], "top_products_by_units": [], "top_categories": [],
        "top_regions": [], "monthly": [], "yearly": [],
    }


def compute_kpis(std):
    """All headline business numbers for the (already filtered) data."""
    if std.empty:
        return empty_kpis()

    total_revenue = float(std["revenue"].sum())
    has_profit = "profit" in std.columns
    total_profit = float(std["profit"].sum()) if has_profit else None
    total_orders = int(std["order_id"].nunique()) if "order_id" in std.columns else len(std)

    monthly = monthly_table(std)
    month_records = []
    for period, row in monthly.iterrows():
        record = {"month": str(period), "revenue": _money(row["revenue"]),
                  "orders": int(row["orders"]), "growth_pct": _pct(row["growth_pct"])}
        if has_profit:
            record["profit"] = _money(row["profit"])
        month_records.append(record)

    latest = monthly.iloc[-1]
    mom_growth = _pct(latest["growth_pct"]) if len(monthly) > 1 else None
    first_revenue = float(monthly["revenue"].iloc[0])
    overall_growth = None
    if len(monthly) > 1 and first_revenue > 0:
        overall_growth = _pct((float(latest["revenue"]) - first_revenue) / first_revenue * 100)

    yearly = std.groupby(std["date"].dt.year).agg(revenue=("revenue", "sum"))
    yearly_records = [{"year": int(year), "revenue": _money(row["revenue"])}
                      for year, row in yearly.iterrows()]

    best_period = monthly["revenue"].idxmax()
    worst_period = monthly["revenue"].idxmin()
    return {
        "total_revenue": _money(total_revenue),
        "total_profit": _money(total_profit) if has_profit else None,
        "total_orders": total_orders,
        "average_order_value": _money(total_revenue / total_orders) if total_orders else 0.0,
        "profit_margin_pct": _pct(total_profit / total_revenue * 100)
        if has_profit and total_revenue else None,
        "total_units": int(round(std["quantity"].sum())) if "quantity" in std.columns else None,
        "unique_customers": int(std["customer"].nunique()) if "customer" in std.columns else None,
        "date_start": std["date"].min().strftime("%Y-%m-%d"),
        "date_end": std["date"].max().strftime("%Y-%m-%d"),
        "latest_month": str(monthly.index[-1]),
        "latest_month_revenue": _money(latest["revenue"]),
        "latest_month_complete": bool(std["date"].max().is_month_end),
        "mom_growth_pct": mom_growth,
        "overall_growth_pct": overall_growth,
        "best_month": {"month": str(best_period),
                       "revenue": _money(monthly.loc[best_period, "revenue"])},
        "worst_month": {"month": str(worst_period),
                        "revenue": _money(monthly.loc[worst_period, "revenue"])},
        "top_products": group_summary(std, "product", 5),
        "top_products_by_units": group_summary(std, "product", 5, sort_by="units"),
        "top_categories": group_summary(std, "category", 6),
        "top_regions": group_summary(std, "region", 8),
        "monthly": month_records,
        "yearly": yearly_records,
    }


# ------------------------------------------------- 4. simple ML: forecast ----
def forecast_revenue(monthly_records, periods=3):
    """Fit a straight line (Linear Regression) through monthly revenue.

    x = month number (0, 1, 2 ...)   y = revenue.   Then extend the line.
    Needs at least 4 months, otherwise returns None.
    """
    if len(monthly_records) < 4:
        return None
    revenue = np.array([m["revenue"] for m in monthly_records], dtype=float)
    month_numbers = np.arange(len(revenue)).reshape(-1, 1)

    model = LinearRegression().fit(month_numbers, revenue)
    future_numbers = np.arange(len(revenue), len(revenue) + periods).reshape(-1, 1)
    predictions = np.maximum(model.predict(future_numbers), 0)

    last_month = pd.Period(monthly_records[-1]["month"], freq="M")
    labels = [str(last_month + step) for step in range(1, periods + 1)]
    return {
        "labels": labels,
        "values": [round(float(v), 2) for v in predictions],
        "slope_per_month": round(float(model.coef_[0]), 2),
        "r2": round(float(model.score(month_numbers, revenue)), 3),
    }


# ---------------------------------------------------------- 5. EDA tools ----
def describe_numeric(df):
    """Mean, median, mode, spread and outliers for every numeric column."""
    rows = []
    for column in df.columns:
        if not pdt.is_numeric_dtype(df[column]) or pdt.is_bool_dtype(df[column]):
            continue
        values = df[column].dropna().to_numpy(dtype=float)
        if values.size == 0:
            continue
        q1, median, q3 = np.percentile(values, [25, 50, 75])
        iqr = q3 - q1
        outliers = int(((values < q1 - 1.5 * iqr) | (values > q3 + 1.5 * iqr)).sum())
        mode_values = pd.Series(values).mode()
        rows.append({
            "column": column,
            "count": int(values.size),
            "mean": round(float(np.mean(values)), 2),
            "median": round(float(median), 2),
            "mode": round(float(mode_values.iloc[0]), 2) if len(mode_values) else None,
            "std": round(float(np.std(values, ddof=1)), 2) if values.size > 1 else 0.0,
            "variance": round(float(np.var(values, ddof=1)), 2) if values.size > 1 else 0.0,
            "min": round(float(values.min()), 2),
            "q1": round(float(q1), 2),
            "q3": round(float(q3), 2),
            "max": round(float(values.max()), 2),
            "outliers": outliers,
        })
    return rows


def describe_categorical(df, max_unique=60):
    """Most common values of text columns that have a manageable number of values."""
    rows = []
    for column in df.columns:
        if pdt.is_numeric_dtype(df[column]) or pdt.is_datetime64_any_dtype(df[column]):
            continue
        counts = df[column].astype(str).value_counts()
        if counts.size > max_unique:
            continue
        rows.append({
            "column": column,
            "unique": int(counts.size),
            "top": [{"value": str(v), "count": int(c)} for v, c in counts.head(5).items()],
        })
    return rows


def correlation_matrix(df, max_columns=10):
    """Pearson correlation between numeric columns (-1 to +1)."""
    numeric = [c for c in df.columns
               if pdt.is_numeric_dtype(df[c]) and not pdt.is_bool_dtype(df[c])
               and df[c].nunique() > 1][:max_columns]
    if len(numeric) < 2:
        return None
    matrix = df[numeric].corr()
    pairs = []
    for i, first in enumerate(numeric):
        for second in numeric[i + 1:]:
            pairs.append((first, second, float(matrix.loc[first, second])))
    pairs.sort(key=lambda p: abs(p[2]), reverse=True)
    strongest = {"first": pairs[0][0], "second": pairs[0][1], "value": round(pairs[0][2], 2)}
    return {"columns": numeric, "matrix": matrix.round(2).to_numpy().tolist(),
            "strongest": strongest}


def revenue_histogram(std, bins=20):
    """Bin edges and counts for a revenue histogram (computed with NumPy)."""
    if std.empty:
        return None
    counts, edges = np.histogram(std["revenue"].to_numpy(dtype=float), bins=bins)
    centers = (edges[:-1] + edges[1:]) / 2
    return {"centers": [round(float(c), 2) for c in centers],
            "counts": [int(c) for c in counts]}


def eda_summary(df, std):
    """Everything the 'Explore data' tab shows."""
    return {
        "rows": int(len(df)),
        "columns": int(df.shape[1]),
        "numeric": describe_numeric(df),
        "categorical": describe_categorical(df),
        "correlation": correlation_matrix(df),
        "histogram": revenue_histogram(std),
    }
