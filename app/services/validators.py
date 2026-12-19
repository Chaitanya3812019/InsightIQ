"""Input validation for the registration and login forms."""
import re

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")


def validate_registration(full_name, email, password, confirm_password):
    """Return a list of error messages (empty list = everything is valid)."""
    errors = []

    if len(full_name) < 2 or len(full_name) > 100:
        errors.append("Name must be between 2 and 100 characters.")

    if not EMAIL_PATTERN.match(email) or len(email) > 150:
        errors.append("Please enter a valid email address.")

    errors.extend(validate_password(password, confirm_password))
    return errors


def validate_password(password, confirm_password):
    """Password rules shared by registration and 'change password'."""
    errors = []
    if len(password) < 8:
        errors.append("Password must be at least 8 characters long.")
    elif not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        errors.append("Password must contain at least one letter and one number.")
    if password != confirm_password:
        errors.append("Password and confirmation do not match.")
    return errors


def is_safe_redirect(target):
    """Only allow redirects to pages inside our own site ('/something')."""
    return bool(target) and target.startswith("/") and not target.startswith("//")
