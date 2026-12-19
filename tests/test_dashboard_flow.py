"""Day 7 tests: dashboard page and its JSON APIs."""
from tests.conftest import get_token, post, register_and_login, upload_sample
import json


def test_api_requires_login(client):
    assert client.get("/api/datasets/1/dashboard").status_code == 401


def test_dashboard_is_blocked_until_data_is_cleaned(client):
    register_and_login(client)
    dataset_id = upload_sample(client)
    assert client.get(f"/datasets/{dataset_id}/analytics").status_code == 302
    assert client.get(f"/api/datasets/{dataset_id}/dashboard").status_code == 400


def test_dashboard_kpis_charts_filters_and_eda(client):
    register_and_login(client)
    dataset_id = upload_sample(client)
    post(client, f"/datasets/{dataset_id}/clean")
    assert client.get(f"/datasets/{dataset_id}/analytics").status_code == 200

    data = client.get(f"/api/datasets/{dataset_id}/dashboard").get_json()
    assert data["kpis"]["total_orders"] > 1000
    assert set(data["charts"]) >= {"revenue_trend", "top_products", "category_share"}
    assert data["forecast"]["labels"][0] == "2025-01"

    filtered = client.get(
        f"/api/datasets/{dataset_id}/dashboard?category=Fashion&start=2024-01-01"
    ).get_json()
    assert 0 < filtered["kpis"]["total_orders"] < data["kpis"]["total_orders"]

    eda = client.get(f"/api/datasets/{dataset_id}/eda").get_json()
    assert eda["eda"]["numeric"] and "correlation" in eda["charts"]


def test_excel_and_alt_column_files_reach_the_dashboard(client):
    register_and_login(client)
    for name in ("sales_sample_clean.xlsx", "store_sales_alt_columns.csv"):
        dataset_id = upload_sample(client, name)
        post(client, f"/datasets/{dataset_id}/clean")
        data = client.get(f"/api/datasets/{dataset_id}/dashboard").get_json()
        assert data["kpis"]["total_orders"] > 100


def test_new_mapping_blocks_dashboard_until_cleaned_again(client):
    register_and_login(client)
    dataset_id = upload_sample(client, "mini_sales.csv")
    post(client, f"/datasets/{dataset_id}/clean")
    assert client.get(f"/api/datasets/{dataset_id}/dashboard").status_code == 200
    form = {f: "" for f in ["order_id", "date", "product", "category", "region", "customer",
                            "quantity", "unit_price", "revenue", "profit"]}
    form.update(date="order_date", revenue="revenue")
    post(client, f"/datasets/{dataset_id}/mapping", form)
    assert client.get(f"/api/datasets/{dataset_id}/dashboard").status_code == 400


def test_other_users_cannot_use_the_api(client):
    register_and_login(client, "a@example.com")
    dataset_id = upload_sample(client, "mini_sales.csv")
    post(client, f"/datasets/{dataset_id}/clean")
    post(client, "/logout")
    register_and_login(client, "b@example.com")
    assert client.get(f"/api/datasets/{dataset_id}/dashboard").status_code == 404


def test_snapshot_is_saved_to_history(app, client):
    from app.db import query_one
    register_and_login(client)
    dataset_id = upload_sample(client, "mini_sales.csv")
    post(client, f"/datasets/{dataset_id}/clean")
    response = client.post(f"/api/datasets/{dataset_id}/snapshot",
                           data=json.dumps({"category": "Fitness"}),
                           content_type="application/json",
                           headers={"X-CSRF-Token": get_token(client)})
    assert response.get_json()["ok"] is True
    with app.app_context():
        row = query_one("SELECT COUNT(*) AS n FROM analysis_history "
                        "WHERE analysis_type = 'kpi_snapshot'")
    assert row["n"] == 1


def test_plotly_library_is_served(client):
    response = client.get("/plotly.min.js")
    assert response.status_code == 200 and len(response.data) > 100_000
