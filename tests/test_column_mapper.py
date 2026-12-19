from app.services.column_mapper import detect_column_map, is_ready_for_analysis


def test_standard_names_are_detected():
    cols = ["order_id", "order_date", "customer_name", "region", "category", "product",
            "quantity", "unit_price", "revenue", "profit"]
    mapping = detect_column_map(cols)
    assert mapping["date"] == "order_date"
    assert mapping["revenue"] == "revenue"
    assert mapping["customer"] == "customer_name"
    assert is_ready_for_analysis(mapping)


def test_different_names_are_detected():
    cols = ["invoice_no", "invoice_date", "item", "department", "state", "qty", "price",
            "total_sales", "gross_profit"]
    mapping = detect_column_map(cols)
    assert mapping["order_id"] == "invoice_no"
    assert mapping["product"] == "item"
    assert mapping["category"] == "department"
    assert mapping["region"] == "state"
    assert mapping["revenue"] == "total_sales"
    assert mapping["profit"] == "gross_profit"


def test_a_column_is_never_used_twice():
    mapping = detect_column_map(["date", "sales", "profit"])
    used = [v for v in mapping.values() if v]
    assert len(used) == len(set(used))


def test_readiness_rules():
    assert not is_ready_for_analysis({"date": "d"})
    assert is_ready_for_analysis({"date": "d", "quantity": "q", "unit_price": "p"})
    assert not is_ready_for_analysis({"revenue": "r"})
