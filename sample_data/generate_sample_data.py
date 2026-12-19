"""Create test datasets for InsightIQ.

Run from the project root:   python sample_data/generate_sample_data.py

Creates 4 files inside sample_data/:
  mini_sales.csv              tiny clean file (12 rows) for a first quick test
  sales_sample_dirty.csv      ~1,300 rows with missing values, duplicates, text numbers
  sales_sample_clean.xlsx     400 clean rows in an Excel file
  store_sales_alt_columns.csv 300 rows with different column names + day/month/year dates
"""
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).parent
rng = np.random.default_rng(42)          # fixed seed = same data every time

# (product, category, base price, profit margin)
PRODUCTS = [
    ("Wireless Earbuds", "Electronics", 2499, 0.28),
    ("Smart Watch", "Electronics", 5999, 0.22),
    ("Bluetooth Speaker", "Electronics", 3299, 0.25),
    ("Denim Jacket", "Fashion", 2799, 0.35),
    ("Running Shoes", "Fashion", 3499, 0.30),
    ("Leather Wallet", "Fashion", 1199, 0.40),
    ("Air Fryer", "Home & Kitchen", 4599, 0.24),
    ("Mixer Grinder", "Home & Kitchen", 3999, 0.26),
    ("Cotton Bedsheet", "Home & Kitchen", 1599, 0.38),
    ("Yoga Mat", "Fitness", 899, 0.42),
    ("Dumbbell Set", "Fitness", 2999, 0.27),
    ("Protein Powder", "Fitness", 1999, 0.20),
]
PRODUCT_WEIGHTS = np.array([9, 5, 7, 6, 8, 10, 4, 6, 9, 11, 5, 7], dtype=float)
PRODUCT_WEIGHTS /= PRODUCT_WEIGHTS.sum()
REGIONS = ["North", "South", "East", "West"]
REGION_WEIGHTS = [0.22, 0.34, 0.16, 0.28]
FIRST = ["Aarav", "Vivaan", "Ananya", "Diya", "Rahul", "Priya", "Kiran", "Sneha",
         "Arjun", "Meera", "Rohan", "Isha", "Karthik", "Pooja", "Nikhil", "Divya"]
LAST = ["Sharma", "Reddy", "Iyer", "Patel", "Rao", "Nair", "Gupta", "Singh", "Das", "Khan"]


def build_clean_sales():
    """Two years (2023-2024) of orders with a growth trend and a festive-season peak."""
    rows = []
    order_number = 10000
    for month_index, month_start in enumerate(pd.date_range("2023-01-01", periods=24, freq="MS")):
        seasonal = {10: 1.25, 11: 1.45, 12: 1.35}.get(month_start.month, 1.0)
        orders = int((38 + 1.4 * month_index) * seasonal)
        days_in_month = month_start.days_in_month
        for _ in range(orders):
            order_number += 1
            p = rng.choice(len(PRODUCTS), p=PRODUCT_WEIGHTS)
            product, category, base_price, margin = PRODUCTS[p]
            quantity = int(rng.choice([1, 2, 3, 4], p=[0.55, 0.25, 0.14, 0.06]))
            unit_price = int(round(base_price * rng.uniform(0.92, 1.0)))
            revenue = quantity * unit_price
            profit = round(revenue * margin * rng.uniform(0.85, 1.15), 2)
            rows.append({
                "order_id": f"ORD-{order_number}",
                "order_date": month_start + pd.Timedelta(days=int(rng.integers(0, days_in_month))),
                "customer_name": f"{rng.choice(FIRST)} {rng.choice(LAST)}",
                "region": rng.choice(REGIONS, p=REGION_WEIGHTS),
                "category": category,
                "product": product,
                "quantity": quantity,
                "unit_price": unit_price,
                "revenue": revenue,
                "profit": profit,
            })
    return pd.DataFrame(rows)


def to_title_columns(df):
    """order_date -> 'Order Date', 'order_id' -> 'Order ID'."""
    names = {c: c.replace("_", " ").title().replace("Id", "ID") for c in df.columns}
    return df.rename(columns=names)


def make_dirty_csv(clean):
    df = to_title_columns(clean).copy()
    df["Order Date"] = df["Order Date"].dt.strftime("%Y-%m-%d")
    df["Unit Price"] = df["Unit Price"].astype(object)
    n = len(df)

    def pick(count):
        return rng.choice(n, size=count, replace=False)

    df.loc[pick(12), "Quantity"] = np.nan                 # missing quantity
    df.loc[pick(15), "Region"] = np.nan                   # missing region
    df.loc[pick(10), "Profit"] = np.nan                   # missing profit
    df.loc[pick(8), "Customer Name"] = "N/A"              # placeholder text
    df.loc[pick(6), "Order Date"] = "not available"       # invalid date
    df.loc[pick(5), "Revenue"] = np.nan                   # missing revenue
    for index in pick(25):                                # messy capitalisation / spaces
        df.loc[index, "Category"] = rng.choice([" electronics", "FASHION ", "fitness"])
    for index in pick(30):                                # numbers stored as text
        df.loc[index, "Unit Price"] = f"{int(df.loc[index, 'Unit Price']):,}"

    duplicates = df.sample(20, random_state=1)            # exact duplicate rows
    empty_rows = pd.DataFrame([[np.nan] * len(df.columns)] * 3, columns=df.columns)
    df = pd.concat([df, duplicates, empty_rows], ignore_index=True)
    df = df.sample(frac=1, random_state=7).reset_index(drop=True)
    df.to_csv(OUT / "sales_sample_dirty.csv", index=False)
    return len(df)


def make_clean_xlsx(clean):
    subset = clean.sample(400, random_state=3).sort_values("order_date")
    to_title_columns(subset).to_excel(OUT / "sales_sample_clean.xlsx", index=False,
                                      engine="openpyxl")


def make_alt_columns_csv(clean):
    subset = clean[clean["order_date"].dt.year == 2024].sample(300, random_state=5)
    subset = subset.sort_values("order_date")
    states = rng.choice(["Andhra Pradesh", "Telangana", "Karnataka", "Tamil Nadu"],
                        size=len(subset), p=[0.35, 0.25, 0.2, 0.2])
    alt = pd.DataFrame({
        "Invoice No": subset["order_id"].str.replace("ORD", "INV").to_numpy(),
        "Invoice Date": subset["order_date"].dt.strftime("%d/%m/%Y").to_numpy(),
        "Item": subset["product"].to_numpy(),
        "Department": subset["category"].to_numpy(),
        "State": states,
        "Qty": subset["quantity"].to_numpy(),
        "Price": subset["unit_price"].to_numpy(),
        "Total Sales": subset["revenue"].to_numpy(),
        "Gross Profit": subset["profit"].to_numpy(),
    })
    alt.to_csv(OUT / "store_sales_alt_columns.csv", index=False)


MINI_CSV = """order_id,order_date,customer_name,region,category,product,quantity,unit_price,revenue,profit
ORD-1,2024-01-05,Aarav Sharma,South,Electronics,Wireless Earbuds,2,2499,4998,1399.44
ORD-2,2024-01-18,Diya Reddy,North,Fashion,Running Shoes,1,3499,3499,1049.70
ORD-3,2024-02-02,Rahul Iyer,West,Fitness,Yoga Mat,3,899,2697,1132.74
ORD-4,2024-02-21,Priya Patel,South,Home & Kitchen,Air Fryer,1,4599,4599,1103.76
ORD-5,2024-03-09,Kiran Rao,East,Electronics,Smart Watch,1,5999,5999,1319.78
ORD-6,2024-03-14,Sneha Nair,South,Fashion,Leather Wallet,2,1199,2398,959.20
ORD-7,2024-03-27,Arjun Gupta,North,Fitness,Dumbbell Set,1,2999,2999,809.73
ORD-8,2024-04-03,Meera Singh,West,Electronics,Bluetooth Speaker,2,3299,6598,1649.50
ORD-9,2024-04-19,Rohan Das,South,Home & Kitchen,Cotton Bedsheet,2,1599,3198,1215.24
ORD-10,2024-05-06,Isha Khan,East,Fashion,Denim Jacket,1,2799,2799,979.65
ORD-11,2024-05-15,Karthik Rao,South,Fitness,Protein Powder,3,1999,5997,1199.40
ORD-12,2024-05-28,Pooja Iyer,North,Electronics,Wireless Earbuds,1,2499,2499,699.72
"""

if __name__ == "__main__":
    clean_sales = build_clean_sales()
    dirty_rows = make_dirty_csv(clean_sales)
    make_clean_xlsx(clean_sales)
    make_alt_columns_csv(clean_sales)
    (OUT / "mini_sales.csv").write_text(MINI_CSV, encoding="utf-8")
    print("mini_sales.csv              12 rows")
    print(f"sales_sample_dirty.csv      {dirty_rows} rows (with problems)")
    print("sales_sample_clean.xlsx     400 rows")
    print("store_sales_alt_columns.csv 300 rows")
    print(f"Clean source data: {len(clean_sales)} orders, "
          f"total revenue {clean_sales['revenue'].sum():,}")
