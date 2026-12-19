"""Day 8 tests: the AI endpoints (offline mode, no API key needed)."""
import json

from tests.conftest import get_token, post, register_and_login, upload_sample


def api_post(client, url, payload):
    return client.post(url, data=json.dumps(payload), content_type="application/json",
                       headers={"X-CSRF-Token": get_token(client)})


def test_insights_and_questions_work_offline(client):
    register_and_login(client)
    dataset_id = upload_sample(client)
    post(client, f"/datasets/{dataset_id}/clean")

    insights = api_post(client, f"/api/datasets/{dataset_id}/insights", {}).get_json()
    assert insights["source"] == "offline" and len(insights["insights"]) >= 4

    answer = api_post(client, f"/api/datasets/{dataset_id}/ask",
                      {"question": "How did Fashion perform in 2024?"}).get_json()
    assert "category = Fashion" in answer["answer"] and "year = 2024" in answer["answer"]


def test_bad_questions_are_rejected(client):
    register_and_login(client)
    dataset_id = upload_sample(client, "mini_sales.csv")
    post(client, f"/datasets/{dataset_id}/clean")
    assert api_post(client, f"/api/datasets/{dataset_id}/ask", {"question": "x"}).status_code == 400
    too_long = {"question": "a" * 501}
    assert api_post(client, f"/api/datasets/{dataset_id}/ask", too_long).status_code == 400


def test_questions_are_saved(app, client):
    from app.db import query_one
    register_and_login(client)
    dataset_id = upload_sample(client, "mini_sales.csv")
    post(client, f"/datasets/{dataset_id}/clean")
    api_post(client, f"/api/datasets/{dataset_id}/ask", {"question": "What is total profit?"})
    with app.app_context():
        row = query_one("SELECT question, answer_source FROM saved_queries")
    assert row["question"] == "What is total profit?" and row["answer_source"] == "offline"
