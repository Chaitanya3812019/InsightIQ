import pandas as pd

from app.services.cleaning import (clean_dataframe, quality_report, text_to_datetime,
                                    text_to_numeric)
from app.services.column_mapper import detect_column_map
from app.services.data_loader import read_dataset
from tests.conftest import SAMPLE_DIR


def load_dirty():
    df = read_dataset(SAMPLE_DIR / "sales_sample_dirty.csv", "csv")
    return df, detect_column_map(list(df.columns))


def test_text_to_numeric_handles_currency_text():
    result = text_to_numeric(pd.Series(["1,299", "Rs 500", "₹2,000.50", "abc", None]))
    assert result.iloc[0] == 1299
    assert result.iloc[2] == 2000.5
    assert result.iloc[3] != result.iloc[3]          # NaN


def test_day_first_dates():
    series = pd.Series(["05/03/2024", "2024-03-05"])
    day_first = text_to_datetime(series, dayfirst=True)
    assert day_first.iloc[0] == pd.Timestamp("2024-03-05")
    assert day_first.iloc[1] == pd.Timestamp("2024-03-05")   # ISO is never swapped
    month_first = text_to_datetime(series, dayfirst=False)
    assert month_first.iloc[0] == pd.Timestamp("2024-05-03")


def test_quality_report_finds_the_planted_problems():
    df, mapping = load_dirty()
    report = quality_report(df, mapping, dayfirst=True)
    assert report["duplicate_rows"] >= 20
    assert report["total_missing_cells"] > 50
    problems = {issue["problem"] for issue in report["type_issues"]}
    assert "Numbers stored as text" in problems
    assert "Dates stored as text" in problems
    assert "Inconsistent capitalisation" in problems
    assert 0 <= report["score"] <= 100


def test_cleaning_fixes_everything():
    df, mapping = load_dirty()
    clean, log, summary = clean_dataframe(df, mapping, dayfirst=True)
    assert summary["duplicates_removed"] >= 20
    assert summary["rows_after"] < summary["rows_before"]
    assert clean.isna().sum().sum() == 0
    assert clean.duplicated().sum() == 0
    assert str(clean["order_date"].dtype).startswith("datetime64")
    assert pd.api.types.is_numeric_dtype(clean["unit_price"])
    assert set(clean["category"].unique()) == {"Electronics", "Fashion", "Fitness",
                                               "Home & Kitchen"}
    assert len(log) >= 5


def test_cleaning_does_not_change_the_input():
    df, mapping = load_dirty()
    before = df.copy()
    clean_dataframe(df, mapping, dayfirst=True)
    pd.testing.assert_frame_equal(df, before)


def test_clean_file_has_no_problems_left():
    df, mapping = load_dirty()
    clean, _, _ = clean_dataframe(df, mapping, dayfirst=True)
    report = quality_report(clean, mapping, dayfirst=True)
    assert report["duplicate_rows"] == 0
    assert report["total_missing_cells"] == 0
