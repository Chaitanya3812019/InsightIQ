"""Guess which column in the user's file plays which business role.

Every company names columns differently ("Sales", "Amount", "Total Revenue").
We call the roles FIELDS and guess the mapping from the column names.
The user can correct the guess on the dataset page.
"""

FIELDS = [
    "order_id", "date", "product", "category", "region",
    "customer", "quantity", "unit_price", "revenue", "profit",
]

FIELD_LABELS = {
    "order_id": "Order / Invoice ID",
    "date": "Date",
    "product": "Product",
    "category": "Category",
    "region": "Region / Location",
    "customer": "Customer",
    "quantity": "Quantity",
    "unit_price": "Unit price",
    "revenue": "Revenue / Sales amount",
    "profit": "Profit",
}

ALIASES = {
    "order_id": ["order_id", "orderid", "invoice_no", "invoice_id", "invoice_number",
                 "transaction_id", "order_number", "order_no", "bill_no"],
    "date": ["order_date", "date", "invoice_date", "transaction_date", "sale_date",
             "sales_date", "purchase_date", "orderdate"],
    "product": ["product", "product_name", "item", "item_name", "sku", "product_title"],
    "category": ["category", "product_category", "department", "segment", "product_type"],
    "region": ["region", "state", "city", "country", "area", "location", "zone"],
    "customer": ["customer", "customer_name", "customer_id", "client", "buyer"],
    "quantity": ["quantity", "qty", "units", "units_sold", "order_quantity"],
    "unit_price": ["unit_price", "unitprice", "price", "selling_price", "rate"],
    "revenue": ["revenue", "sales", "total_sales", "total_amount", "sales_amount",
                "total_revenue", "net_sales", "amount"],
    "profit": ["profit", "net_profit", "gross_profit", "profit_amount"],
}


def detect_column_map(columns):
    """Return {field: column_name or None} for every field in FIELDS."""
    mapping = {field: None for field in FIELDS}
    used = set()

    # Pass 1: the column name is exactly one of the known aliases.
    for field in FIELDS:
        for alias in ALIASES[field]:
            if alias in columns and alias not in used:
                mapping[field] = alias
                used.add(alias)
                break

    # Pass 2: the column name CONTAINS a (longer) alias, e.g. "total_sales_inr".
    for field in FIELDS:
        if mapping[field] is not None:
            continue
        for alias in ALIASES[field]:
            if len(alias) < 5:
                continue
            match = next((c for c in columns if alias in c and c not in used), None)
            if match:
                mapping[field] = match
                used.add(match)
                break

    return mapping


def is_ready_for_analysis(column_map):
    """A dashboard needs a date and either revenue or (quantity x unit price)."""
    has_date = bool(column_map.get("date"))
    has_revenue = bool(column_map.get("revenue")) or (
        bool(column_map.get("quantity")) and bool(column_map.get("unit_price"))
    )
    return has_date and has_revenue
