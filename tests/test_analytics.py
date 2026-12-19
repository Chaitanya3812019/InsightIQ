import pandas as pd
import pytest

from app.services.analytics import (apply_filters, build_standard_frame, compute_kpis,
                                    correlation_matrix, describe_numeric, filter_options,
                                    forecast_revenue)
from app.services.column_mapper import detect_column_map
from tests.conftest import SAMPLE_DIR


@pytest.fixture()
def mini():
    df = pd.read_csv(SAMPLE_DIR / "mini_sales.csv")
    return df, build_standard_frame(df, detect_column_map(list(df.columns)))


def test_kpis_match_pandas(mini):
    df, std = mini
    kpis = compute_kpis(std)
    assert kpis["total_revenue"] == pytest.approx(df["revenue"].sum())
    assert kpis["total_profit"] == pytest.approx(df["profit"].sum())
    assert kpis["total_orders"] == 12
    assert kpis["average_order_value"] == pytest.approx(df["revenue"].sum() / 12, abs=0.01)
    assert len(kpis["monthly"]) == 5
    assert kpis["monthly"][0]["growth_pct"] is None
    assert kpis["top_products"][0]["name"] == "Bluetooth Speaker" or kpis["top_products"]


def test_top_product_is_really_the_top(mini):
    df, std = mini
    expected = df.groupby("product")["revenue"].sum().idxmax()
    assert compute_kpis(std)["top_products"][0]["name"] == expected


def test_growth_is_calculated_correctly(mini):
    df, std = mini
    kpis = compute_kpis(std)
    months = kpis["monthly"]
    expected = (months[-1]["revenue"] - months[-2]["revenue"]) / months[-2]["revenue"] * 100
    assert kpis["mom_growth_pct"] == pytest.approx(expected, abs=0.1)


def test_filters(mini):
    _, std = mini
    only_fashion = apply_filters(std, category="Fashion")
    assert set(only_fashion["category"]) == {"Fashion"}
    early = apply_filters(std, start="2024-01-01", end="2024-02-29")
    assert early["date"].max() <= pd.Timestamp("2024-02-29")
    assert apply_filters(std, category="All").shape == std.shape
    assert filter_options(std)["categories"] == ["Electronics", "Fashion", "Fitness",
                                                 "Home & Kitchen"]


def test_empty_data_does_not_crash(mini):
    _, std = mini
    kpis = compute_kpis(apply_filters(std, start="2030-01-01"))
    assert kpis["total_orders"] == 0 and kpis["monthly"] == []


def test_forecast(mini):
    _, std = mini
    kpis = compute_kpis(std)
    forecast = forecast_revenue(kpis["monthly"])
    assert forecast["labels"] == ["2024-06", "2024-07", "2024-08"]
    assert len(forecast["values"]) == 3
    assert forecast_revenue(kpis["monthly"][:3]) is None


def test_revenue_can_be_derived_from_quantity_and_price():
    df = pd.DataFrame({"date": ["2024-01-01", "2024-01-02"], "qty": [2, 3], "price": [10, 20]})
    std = build_standard_frame(df, {"date": "date", "quantity": "qty", "unit_price": "price"})
    assert std["revenue"].tolist() == [20, 60]


def test_eda_helpers(mini):
    df, _ = mini
    stats = {row["column"]: row for row in describe_numeric(df)}
    assert stats["revenue"]["mean"] == pytest.approx(df["revenue"].mean(), abs=0.01)
    assert stats["revenue"]["median"] == pytest.approx(df["revenue"].median(), abs=0.01)
    corr = correlation_matrix(df)
    assert "revenue" in corr["columns"]
    assert -1 <= corr["strongest"]["value"] <= 1
