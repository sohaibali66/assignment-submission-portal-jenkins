import pytest

from portal_app import create_app
from storage import list_submissions


@pytest.fixture()
def client(tmp_path):
    db_path = tmp_path / "test_submissions.db"
    app = create_app({"TESTING": True, "DATABASE_PATH": str(db_path)})
    with app.test_client() as test_client:
        yield test_client


def test_valid_submission(client):
    response = client.post(
        "/",
        data={
            "student_name": "Ayesha Khan",
            "registration_number": "FA23-BAI-057",
            "assignment_title": "CI/CD Pipeline Setup",
            "submission_url": "https://example.com/submission/assignment-1",
        },
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert b"Submission saved successfully." in response.data
    assert b"Ayesha Khan" in response.data
    assert b"FA23-BAI-057" in response.data
    assert b"https://example.com/submission/assignment-1" in response.data
    assert len(list_submissions(client.application.config["DATABASE_PATH"])) == 1


def test_missing_registration_number(client):
    response = client.post(
        "/",
        data={
            "student_name": "Ayesha Khan",
            "registration_number": "",
            "assignment_title": "DevOps Lab Mid",
            "submission_url": "https://example.com/submission/assignment-2",
        },
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert b"Registration number is required." in response.data
    assert b"Ayesha Khan" in response.data
    assert b"Submission saved successfully." not in response.data
    assert list_submissions(client.application.config["DATABASE_PATH"]) == []


def test_invalid_submission_url(client):
    response = client.post(
        "/",
        data={
            "student_name": "Ali Hassan",
            "registration_number": "FA23-BAI-101",
            "assignment_title": "Deployment Review",
            "submission_url": "ftp://example.com/invalid",
        },
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert b"Enter a valid HTTP or HTTPS URL." in response.data
    assert b"Ali Hassan" in response.data
    assert b"Submission saved successfully." not in response.data
    assert list_submissions(client.application.config["DATABASE_PATH"]) == []
