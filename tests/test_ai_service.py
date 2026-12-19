import pandas as pd
import pytest

from app.services import ai_service
from app.services.analytics import (build_standard_frame, compute_kpis, forecast_revenue)
from app.services.column_mapper import detect_column_map
from tests.conftest import SAMPLE_DIR


@pytest.fixture()
def setup(app):
    df = pd.read_csv(SAMPLE_DIR / "mini_sales.csv")
    std = build_standard_frame(df, detect_column_map(list(df.columns)))
    kpis = compute_kpis(std)
    with app.app_context():
        facts = ai_service.build_facts(kpis, forecast_revenue(kpis["monthly"]), "mini.csv")
    return app, std, kpis, facts


def test_offline_insights_use_real_numbers(setup):
    _, _, kpis, facts = setup
    result = ai_service.local_insights(facts)
    assert any(f"{kpis['total_orders']:,}" in line for line in result["insights"])
    assert result["recommendations"]


def test_offline_answer_mentions_the_right_number(setup):
    _, _, kpis, facts = setup
    answer = ai_service.local_answer("What is the total profit?", facts)
    assert f"{kpis['total_profit']:,.2f}" in answer


def test_question_focus_finds_category_and_month(setup):
    _, std, _, _ = setup
    focus = ai_service.focus_from_question(std, "How did Fashion do in March 2024?")
    assert "category = Fashion" in focus["filters_applied"]
    assert "month = March" in focus["filters_applied"]
    expected = std[(std["category"] == "Fashion") & (std["date"].dt.month == 3)]["revenue"].sum()
    assert focus["kpis"]["total_revenue"] == pytest.approx(expected)


def test_question_without_filters_has_no_focus(setup):
    _, std, _, _ = setup
    assert ai_service.focus_from_question(std, "What may be the reason?") is None


def test_ai_is_called_with_facts_and_rules(setup, monkeypatch):
    app, _, _, facts = setup
    sent = {}

    class FakeResponse:
        status_code = 200

        def json(self):
            return {"choices": [{"message": {"content": "- **Revenue** is healthy."}}]}

    def fake_post(url, headers, json, timeout):
        sent["json"], sent["url"] = json, url
        return FakeResponse()

    monkeypatch.setattr(ai_service.requests, "post", fake_post)
    app.config["AI_API_KEY"] = "test-key"
    try:
        with app.app_context():
            result = ai_service.answer_question("How is revenue?", facts)
    finally:
        app.config["AI_API_KEY"] = ""
    assert result["source"] == "ai"
    assert "**" not in result["answer"]
    assert sent["url"].endswith("/chat/completions")
    system, user = sent["json"]["messages"]
    assert "Never invent" in system["content"]
    assert "total_revenue" in user["content"]          # the verified facts were sent


def test_api_failure_falls_back_to_offline(setup, monkeypatch):
    app, _, _, facts = setup

    def broken_post(*args, **kwargs):
        raise ai_service.requests.ConnectionError("no internet")

    monkeypatch.setattr(ai_service.requests, "post", broken_post)
    app.config["AI_API_KEY"] = "test-key"
    try:
        with app.app_context():
            result = ai_service.answer_question("total revenue?", facts)
    finally:
        app.config["AI_API_KEY"] = ""
    assert result["source"] == "offline"
    assert "Could not reach" in result["notice"]


def test_parse_insight_text():
    text = "INSIGHTS\n- One\n- Two\nRECOMMENDATIONS\n1. Do this"
    parsed = ai_service.parse_insight_text(text)
    assert parsed["insights"] == ["One", "Two"]
    assert parsed["recommendations"] == ["Do this"]


def test_offline_answer_uses_the_asked_about_slice(setup):
    app, std, _, facts = setup
    facts["question_focus"] = ai_service.focus_from_question(std, "Top product in Fashion?")
    answer = ai_service.local_answer("Top product in Fashion?", facts)
    assert "category = Fashion" in answer
    fashion_products = {"Running Shoes", "Leather Wallet", "Denim Jacket"}
    top_line = answer.split("Top products by revenue:")[1]
    assert any(name in top_line for name in fashion_products)
    assert "Smart Watch" not in top_line
