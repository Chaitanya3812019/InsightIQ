"""Test the running InsightIQ server through its web API (like Postman, but in Python).

1. Start the app in one terminal:      python run.py
2. Run this in a second terminal:      python scripts/api_smoke_test.py
It creates a temporary account, uploads sample_data/mini_sales.csv, cleans it,
calls the JSON APIs and prints what happened.
"""
import re
import sys
import uuid

import requests

BASE = "http://127.0.0.1:5000"
session = requests.Session()           # a Session keeps the login cookie, like a browser


def csrf_token(html):
    """Every page contains <meta name="csrf-token" content="...">."""
    return re.search(r'name="csrf-token" content="([^"]+)"', html).group(1)


def check(label, response, expected=(200,)):
    ok = response.status_code in expected
    print(f"[{'PASS' if ok else 'FAIL'}] {label}: HTTP {response.status_code}")
    if not ok:
        print("       ", response.text[:200])
        sys.exit(1)
    return response


email = f"smoke-{uuid.uuid4().hex[:8]}@example.com"
password = "Passw0rd123"

# 1. Register
token = csrf_token(session.get(f"{BASE}/register").text)
check("Register", session.post(f"{BASE}/register", data={
    "full_name": "Smoke Test", "email": email, "password": password,
    "confirm_password": password, "csrf_token": token}, allow_redirects=False), (302,))

# 2. Log in (the token changes after login, so read a fresh one afterwards)
token = csrf_token(session.get(f"{BASE}/login").text)
check("Login", session.post(f"{BASE}/login", data={
    "email": email, "password": password, "csrf_token": token}, allow_redirects=False), (302,))
token = csrf_token(check("Open dataset list", session.get(f"{BASE}/datasets")).text)

# 3. Upload a file
with open("sample_data/mini_sales.csv", "rb") as handle:
    response = check("Upload CSV", session.post(
        f"{BASE}/datasets/upload", data={"csrf_token": token},
        files={"file": ("mini_sales.csv", handle, "text/csv")}, allow_redirects=False), (302,))
dataset_id = re.search(r"/datasets/(\d+)", response.headers["Location"]).group(1)

# 4. Clean it
check("Clean data", session.post(f"{BASE}/datasets/{dataset_id}/clean",
                                 data={"csrf_token": token}, allow_redirects=False), (302,))

# 5. JSON APIs
dashboard = check("Dashboard API", session.get(
    f"{BASE}/api/datasets/{dataset_id}/dashboard?category=Fashion")).json()
print("       Fashion revenue:", dashboard["kpis"]["total_revenue"],
      "| charts:", sorted(dashboard["charts"]))

headers = {"X-CSRF-Token": token}
answer = check("Ask a question", session.post(
    f"{BASE}/api/datasets/{dataset_id}/ask", headers=headers,
    json={"question": "What is the total profit?"})).json()
print("       Answer:", answer["answer"], f"({answer['source']})")

# 6. Security checks
check("API without login is refused",
      requests.get(f"{BASE}/api/datasets/{dataset_id}/dashboard"), (401,))
check("POST without CSRF token is refused",
      session.post(f"{BASE}/api/datasets/{dataset_id}/ask", json={"question": "hello?"}), (400,))
print("All API checks passed.")
