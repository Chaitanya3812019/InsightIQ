"""Day 5 tests: upload, quality report, column mapping, cleaning, ownership, delete."""
import io
from pathlib import Path

from app.db import query_one
from tests.conftest import post, register_and_login, upload_sample


def test_upload_rejects_wrong_type_fake_excel_and_empty_file(client):
    register_and_login(client)
    bad = post(client, "/datasets/upload", {"file": (io.BytesIO(b"hello"), "notes.txt")},
               content_type="multipart/form-data", follow_redirects=True)
    assert b"Only these file types" in bad.data
    fake = post(client, "/datasets/upload", {"file": (io.BytesIO(b"not a zip"), "x.xlsx")},
                content_type="multipart/form-data", follow_redirects=True)
    assert b"could not read" in fake.data
    empty = post(client, "/datasets/upload", {"file": (io.BytesIO(b"a,b\n"), "e.csv")},
                 content_type="multipart/form-data", follow_redirects=True)
    assert b"no data rows" in empty.data


def test_upload_shows_quality_report_then_cleaning_works(client):
    register_and_login(client)
    dataset_id = upload_sample(client)

    assert client.get(f"/datasets/{dataset_id}").status_code == 302   # old URL redirects
    page = client.get(f"/datasets/{dataset_id}/quality")
    assert page.status_code == 200
    assert b"Data quality report" in page.data and b"Numbers stored as text" in page.data
    assert b"Needs cleaning" in client.get("/datasets").data

    cleaned = post(client, f"/datasets/{dataset_id}/clean", follow_redirects=True)
    assert b"Data cleaned successfully" in cleaned.data
    assert b"Removed duplicate rows" in cleaned.data
    assert b"Cleaned" in client.get("/datasets").data


def test_excel_and_alt_column_files_upload_and_clean(client):
    register_and_login(client)
    for name in ("sales_sample_clean.xlsx", "store_sales_alt_columns.csv"):
        dataset_id = upload_sample(client, name)
        response = post(client, f"/datasets/{dataset_id}/clean", follow_redirects=True)
        assert b"Data cleaned successfully" in response.data


def test_column_mapping_form_validates_and_resets_cleaning(client):
    register_and_login(client)
    dataset_id = upload_sample(client, "mini_sales.csv")
    post(client, f"/datasets/{dataset_id}/clean")
    form = {f: "" for f in ["order_id", "date", "product", "category", "region", "customer",
                            "quantity", "unit_price", "revenue", "profit"]}
    form.update(date="order_date", revenue="profit")
    response = post(client, f"/datasets/{dataset_id}/mapping", form, follow_redirects=True)
    assert b"Column mapping saved" in response.data
    assert b"Needs cleaning" in response.data          # the cleaned copy was reset
    form["revenue"] = "not_a_column"                   # never trust form values
    assert post(client, f"/datasets/{dataset_id}/mapping", form).status_code == 400


def test_users_cannot_see_each_others_data(client):
    register_and_login(client, "a@example.com")
    dataset_id = upload_sample(client, "mini_sales.csv")
    post(client, "/logout")
    register_and_login(client, "b@example.com")
    assert client.get(f"/datasets/{dataset_id}/quality").status_code == 404
    assert post(client, f"/datasets/{dataset_id}/clean").status_code == 404
    assert post(client, f"/datasets/{dataset_id}/delete").status_code == 404


def test_delete_removes_database_rows_and_files(app, client):
    register_and_login(client)
    dataset_id = upload_sample(client, "mini_sales.csv")
    post(client, f"/datasets/{dataset_id}/clean")
    with app.app_context():
        row = query_one("SELECT user_id, stored_filename FROM datasets")
    stored = Path(app.config["UPLOAD_FOLDER"]) / str(row["user_id"]) / row["stored_filename"]
    assert stored.exists()
    post(client, f"/datasets/{dataset_id}/delete")
    assert not stored.exists()
    with app.app_context():
        assert query_one("SELECT COUNT(*) AS n FROM datasets")["n"] == 0
        assert query_one("SELECT COUNT(*) AS n FROM analysis_history")["n"] == 0
