import json

import pytest

from receiver import app


@pytest.fixture()
def client(tmp_path):
    app.config.update(
        TESTING=True,
        REPORT_AUTH_TOKEN="test-secret",
        REPORT_PATH=tmp_path / "received-report.json",
    )
    with app.test_client() as test_client:
        yield test_client
    app.config.update(REPORT_AUTH_TOKEN=None)


def valid_payload():
    return {
        "repository": "owner/project",
        "branch": "main",
        "commit_sha": "0123456789abcdef",
        "run_id": "12345",
        "timestamp": "2026-11-09T00:00:00+00:00",
        "tests": [
            {
                "classname": "test_app",
                "name": "test_valid",
                "result": "passed",
                "failure_message": None,
            }
        ],
        "total_tests": 1,
        "passed_tests": 1,
        "failed_tests": 0,
        "skipped_tests": 0,
        "overall_status": "passed",
    }


def test_report_requires_configured_authentication(client):
    app.config["REPORT_AUTH_TOKEN"] = None

    response = client.post("/report", json=valid_payload())

    assert response.status_code == 503


def test_report_rejects_invalid_authentication(client):
    response = client.post(
        "/report",
        json=valid_payload(),
        headers={"Authorization": "Bearer wrong-secret"},
    )

    assert response.status_code == 401


def test_report_saves_valid_authenticated_payload(client, tmp_path):
    payload = valid_payload()
    response = client.post(
        "/report",
        json=payload,
        headers={"Authorization": "Bearer test-secret"},
    )

    assert response.status_code == 200
    assert json.loads((tmp_path / "received-report.json").read_text(encoding="utf-8")) == payload


def test_report_saves_failed_test_results(client, tmp_path):
    payload = valid_payload()
    payload["tests"][0]["result"] = "failed"
    payload["tests"][0]["failure_message"] = "assertion failed"
    payload["passed_tests"] = 0
    payload["failed_tests"] = 1
    payload["overall_status"] = "failed"

    response = client.post(
        "/report",
        json=payload,
        headers={"Authorization": "Bearer test-secret"},
    )

    assert response.status_code == 200
    saved_report = json.loads((tmp_path / "received-report.json").read_text(encoding="utf-8"))
    assert saved_report["overall_status"] == "failed"
    assert saved_report["failed_tests"] == 1


def test_report_rejects_inconsistent_test_counts(client):
    payload = valid_payload()
    payload["failed_tests"] = 1

    response = client.post(
        "/report",
        json=payload,
        headers={"Authorization": "Bearer test-secret"},
    )

    assert response.status_code == 400
    assert b"Test counts do not match" in response.data
