"""Day 3 tests: registration, login, sessions and CSRF protection."""
from app.db import query_one
from tests.conftest import get_token, post, register_and_login


def test_public_pages_load(client):
    assert client.get("/").status_code == 200
    assert client.get("/login").status_code == 200
    assert client.get("/register").status_code == 200


def test_protected_page_redirects_to_login(client):
    response = client.get("/datasets")
    assert response.status_code == 302 and "/login" in response.headers["Location"]


def test_register_login_logout(client):
    response = register_and_login(client)
    assert response.status_code == 302
    assert client.get("/datasets").status_code == 200
    post(client, "/logout")
    assert client.get("/datasets").status_code == 302


def test_duplicate_email_and_weak_password(client):
    register_and_login(client)
    again = post(client, "/register", {"full_name": "Other", "email": "amit@example.com",
                                       "password": "Passw0rd123",
                                       "confirm_password": "Passw0rd123"})
    assert b"already exists" in again.data
    weak = post(client, "/register", {"full_name": "Other", "email": "o@example.com",
                                      "password": "abc", "confirm_password": "abc"})
    assert b"at least 8" in weak.data


def test_wrong_password_rejected(client):
    register_and_login(client)
    post(client, "/logout")
    response = post(client, "/login", {"email": "amit@example.com", "password": "wrong"})
    assert response.status_code == 401


def test_passwords_are_stored_hashed(app, client):
    register_and_login(client)
    with app.app_context():
        row = query_one("SELECT password_hash FROM users")
    assert row["password_hash"] != "Passw0rd123"
    assert row["password_hash"].startswith(("scrypt:", "pbkdf2:"))


def test_post_without_csrf_token_is_rejected(client):
    response = client.post("/login", data={"email": "a@b.com", "password": "x"})
    assert response.status_code == 400


def test_open_redirect_is_blocked(client):
    register_and_login(client)
    post(client, "/logout")
    response = client.post("/login?next=https://evil.com", data={
        "email": "amit@example.com", "password": "Passw0rd123",
        "csrf_token": get_token(client)})
    assert "evil.com" not in response.headers["Location"]


def test_app_refuses_to_start_with_the_default_secret_key():
    import pytest
    from app import create_app
    with pytest.raises(RuntimeError):
        create_app({"SECRET_KEY": "dev-only-change-me", "DEBUG": False, "TESTING": False})
