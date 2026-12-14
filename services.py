from urllib.parse import urlparse


def validate_submission(form_data):
    errors = {}
    required_fields = {
        "student_name": "Student name is required.",
        "registration_number": "Registration number is required.",
        "assignment_title": "Assignment title is required.",
        "submission_url": "Submission URL is required.",
    }

    for field_name, message in required_fields.items():
        value = form_data.get(field_name, "")
        if value is None or not str(value).strip():
            errors[field_name] = message

    url_value = str(form_data.get("submission_url", "")).strip()
    if url_value and not is_valid_url(url_value):
        errors["submission_url"] = "Enter a valid HTTP or HTTPS URL."

    return errors


def is_valid_url(value):
    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"}:
        return False
    if not parsed.netloc:
        return False
    if parsed.netloc.startswith("."):
        return False
    hostname = parsed.hostname or ""
    if not hostname:
        return False
    if hostname.count(".") == 0 and hostname not in {"localhost"}:
        return False
    return True
