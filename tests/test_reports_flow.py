"""Day 9 tests: PDF/Excel reports and the history page."""
import json

from app.db import query_one
from tests.conftest import get_token, post, register_and_login, upload_sample


def test_pdf_and_excel_reports_download(client):
    register_and_login(client)
    dataset_id = upload_sample(client)
    post(client, f"/datasets/{dataset_id}/clean")

    pdf = post(client, f"/datasets/{dataset_id}/report/pdf")
    assert pdf.status_code == 200 and pdf.data.startswith(b"%PDF")
    xlsx = post(client, f"/datasets/{dataset_id}/report/excel")
    assert xlsx.status_code == 200 and xlsx.data.startswith(b"PK")
    assert post(client, f"/datasets/{dataset_id}/report/exe").status_code == 404


def test_report_before_cleaning_is_refused(client):
    register_and_login(client)
    dataset_id = upload_sample(client, "mini_sales.csv")
    response = post(client, f"/datasets/{dataset_id}/report/pdf", follow_redirects=True)
    assert b"Clean the dataset first" in response.data


def test_history_page_lists_everything(client):
    register_and_login(client)
    dataset_id = upload_sample(client)
    post(client, f"/datasets/{dataset_id}/clean")
    post(client, f"/datasets/{dataset_id}/report/pdf")
    client.post(f"/api/datasets/{dataset_id}/snapshot", data=json.dumps({}),
                content_type="application/json",
                headers={"X-CSRF-Token": get_token(client)})
    history = client.get("/history").get_data(as_text=True)
    for word in ("upload", "cleaning", "report", "kpi_snapshot"):
        assert word in history
    assert "Download" in client.get("/reports").get_data(as_text=True)
    assert client.get("/reports/1/download").status_code == 200
    assert client.get("/reports/999/download").status_code == 404


def test_other_user_cannot_download_my_report(client):
    register_and_login(client, "a@example.com")
    dataset_id = upload_sample(client, "mini_sales.csv")
    post(client, f"/datasets/{dataset_id}/clean")
    post(client, f"/datasets/{dataset_id}/report/pdf")
    post(client, "/logout")
    register_and_login(client, "b@example.com")
    assert client.get("/reports/1/download").status_code == 404


def test_deleting_a_dataset_removes_its_reports(app, client):
    register_and_login(client)
    dataset_id = upload_sample(client, "mini_sales.csv")
    post(client, f"/datasets/{dataset_id}/clean")
    post(client, f"/datasets/{dataset_id}/report/pdf")
    post(client, f"/datasets/{dataset_id}/delete")
    with app.app_context():
        assert query_one("SELECT COUNT(*) AS n FROM reports")["n"] == 0
