"""Sidebar app pages: dashboard home, profile, assistant page, reports page, navigation."""
import json
import re

from werkzeug.security import check_password_hash

from app.db import query_one
from tests.conftest import get_token, post, register_and_login, upload_sample


def api_post(client, url, payload):
    return client.post(url, data=json.dumps(payload), content_type="application/json",
                       headers={"X-CSRF-Token": get_token(client)})


def prepare(client, name="sales_sample_dirty.csv"):
    register_and_login(client)
    dataset_id = upload_sample(client, name)
    post(client, f"/datasets/{dataset_id}/clean")
    return dataset_id


def test_login_goes_to_the_dashboard_and_home_redirects(client):
    response = register_and_login(client)
    assert response.headers["Location"].endswith("/dashboard")
    assert client.get("/").status_code == 302          # logged-in users skip the landing page


def test_dashboard_home_shows_real_counts(client):
    page = client.get("/dashboard")
    assert page.status_code == 302                       # not logged in
    dataset_id = prepare(client)
    html = client.get("/dashboard").get_data(as_text=True)
    assert "Welcome back, Amit" in html
    assert f'data-dataset-id="{dataset_id}"' in html     # featured dataset for the charts
    assert "sales_sample_dirty.csv" in html and "Business overview" in html


def test_dashboard_home_empty_state(client):
    register_and_login(client)
    html = client.get("/dashboard").get_data(as_text=True)
    assert "analyse your first dataset" in html


def test_every_sidebar_page_loads_for_a_logged_in_user(client):
    dataset_id = prepare(client, "mini_sales.csv")
    for url in ("/dashboard", "/datasets", "/datasets/upload", f"/datasets/{dataset_id}/quality",
                f"/datasets/{dataset_id}/analytics", f"/datasets/{dataset_id}/assistant",
                "/reports", "/history", "/profile"):
        assert client.get(url).status_code == 200, url


def test_sidebar_shows_current_dataset_links(client):
    dataset_id = prepare(client, "mini_sales.csv")
    client.get(f"/datasets/{dataset_id}/quality")
    html = client.get("/dashboard").get_data(as_text=True)
    assert "Current dataset" in html and f"/datasets/{dataset_id}/assistant" in html


def test_assistant_and_analytics_are_blocked_until_cleaned(client):
    register_and_login(client)
    dataset_id = upload_sample(client, "mini_sales.csv")
    for page in ("assistant", "analytics"):
        response = client.get(f"/datasets/{dataset_id}/{page}")
        assert response.status_code == 302 and "/quality" in response.headers["Location"]


def test_assistant_page_shows_offline_fallback_message(client):
    dataset_id = prepare(client, "mini_sales.csv")
    html = client.get(f"/datasets/{dataset_id}/assistant").get_data(as_text=True)
    assert "AI is not configured: offline mode" in html and "AI_API_KEY" in html


def test_ai_connection_test_reports_missing_key(client):
    register_and_login(client)
    result = api_post(client, "/api/ai/test", {}).get_json()
    assert result["ok"] is False and result["configured"] is False


def test_saved_questions_appear_on_assistant_and_history_pages(client):
    dataset_id = prepare(client, "mini_sales.csv")
    api_post(client, f"/api/datasets/{dataset_id}/ask", {"question": "What is the total profit?"})
    assert "What is the total profit?" in client.get(
        f"/datasets/{dataset_id}/assistant").get_data(as_text=True)
    assert "What is the total profit?" in client.get("/history").get_data(as_text=True)


def test_reports_page_lists_datasets_and_allows_delete(client):
    dataset_id = prepare(client, "mini_sales.csv")
    post(client, f"/datasets/{dataset_id}/report/pdf")
    html = client.get("/reports").get_data(as_text=True)
    assert "mini_sales.csv" in html and "Generated reports" in html
    assert post(client, "/reports/1/delete").status_code == 302
    assert client.get("/reports/1/download").status_code == 404


def test_other_user_cannot_delete_my_report(client):
    dataset_id = prepare(client, "mini_sales.csv")
    post(client, f"/datasets/{dataset_id}/report/pdf")
    post(client, "/logout")
    register_and_login(client, "b@example.com")
    assert post(client, "/reports/1/delete").status_code == 404


def test_profile_name_and_password_change(app, client):
    register_and_login(client)
    html = client.get("/profile").get_data(as_text=True)
    assert "amit@example.com" in html

    post(client, "/profile/name", {"full_name": "Amit K"})
    assert "Amit K" in client.get("/profile").get_data(as_text=True)

    wrong = post(client, "/profile/password", {"current_password": "nope", "new_password":
                 "NewPass123", "confirm_password": "NewPass123"}, follow_redirects=True)
    assert b"current password is not correct" in wrong.data
    weak = post(client, "/profile/password", {"current_password": "Passw0rd123",
                "new_password": "abc", "confirm_password": "abc"}, follow_redirects=True)
    assert b"at least 8" in weak.data
    ok = post(client, "/profile/password", {"current_password": "Passw0rd123",
              "new_password": "NewPass123", "confirm_password": "NewPass123"},
              follow_redirects=True)
    assert b"Password changed" in ok.data
    with app.app_context():
        row = query_one("SELECT password_hash FROM users")
    assert check_password_hash(row["password_hash"], "NewPass123")

    post(client, "/logout")
    assert post(client, "/login", {"email": "amit@example.com",
                                   "password": "Passw0rd123"}).status_code == 401
    assert post(client, "/login", {"email": "amit@example.com",
                                   "password": "NewPass123"}).status_code == 302


def test_logout_really_ends_the_session(client):
    register_and_login(client)
    assert client.get("/profile").status_code == 200
    post(client, "/logout")
    for url in ("/dashboard", "/profile", "/reports", "/history", "/datasets"):
        assert client.get(url).status_code == 302, url


def test_pages_contain_a_csrf_token_for_scripts(client):
    register_and_login(client)
    assert re.search(r'name="csrf-token" content="[0-9a-f]{32}"',
                     client.get("/dashboard").get_data(as_text=True))
