from app.services.validators import is_safe_redirect, validate_registration


def test_valid_registration_has_no_errors():
    assert validate_registration("Amit Kumar", "amit@example.com", "Passw0rd1", "Passw0rd1") == []


def test_short_password_rejected():
    errors = validate_registration("Amit", "amit@example.com", "abc1", "abc1")
    assert any("8 characters" in e for e in errors)


def test_password_needs_letter_and_number():
    assert validate_registration("Amit", "a@b.com", "12345678", "12345678")
    assert validate_registration("Amit", "a@b.com", "abcdefgh", "abcdefgh")


def test_bad_email_and_mismatch():
    errors = validate_registration("Amit", "not-an-email", "Passw0rd1", "Different1")
    assert len(errors) == 2


def test_safe_redirect():
    assert is_safe_redirect("/datasets")
    assert not is_safe_redirect("https://evil.com")
    assert not is_safe_redirect("//evil.com")
    assert not is_safe_redirect("")
