import hmac
import json
import logging
import os
from datetime import datetime
from pathlib import Path

from flask import Flask, jsonify, request


app = Flask(__name__)
app.config["REPORT_AUTH_TOKEN"] = os.getenv("REPORT_AUTH_TOKEN")
app.config["REPORT_PATH"] = Path(__file__).resolve().parent / "test-report.json"

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")


@app.route("/health", methods=["GET"])
def health_check():
    return jsonify({"status": "ok"}), 200


@app.route("/report", methods=["POST"])
def receive_report():
    expected_token = app.config["REPORT_AUTH_TOKEN"]
    if not expected_token:
        logging.error("Report receiver is not configured with REPORT_AUTH_TOKEN.")
        return jsonify({"error": "Report receiver authentication is not configured."}), 503

    auth_header = request.headers.get("Authorization", "")
    supplied_token = auth_header.removeprefix("Bearer ").strip()
    if not hmac.compare_digest(supplied_token, expected_token):
        logging.warning("Rejected report with invalid Authorization header.")
        return jsonify({"error": "Unauthorized"}), 401

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Request body must be a JSON object."}), 400

    required_strings = ("repository", "branch", "commit_sha", "run_id", "timestamp")
    missing_fields = [field for field in required_strings if not data.get(field)]
    if missing_fields:
        return jsonify({"error": f"Missing required report fields: {missing_fields}"}), 400
    if any(not isinstance(data[field], str) for field in required_strings):
        return jsonify({"error": "Report metadata fields must be strings."}), 400

    try:
        timestamp = datetime.fromisoformat(data["timestamp"].replace("Z", "+00:00"))
    except ValueError:
        return jsonify({"error": "The timestamp must be a valid ISO 8601 value."}), 400
    if timestamp.tzinfo is None:
        return jsonify({"error": "The timestamp must include a timezone."}), 400

    tests = data.get("tests")
    if not isinstance(tests, list):
        return jsonify({"error": "The tests field must be a list."}), 400
    allowed_results = {"passed", "failed", "skipped"}
    for test in tests:
        if (
            not isinstance(test, dict)
            or not isinstance(test.get("name"), str)
            or not isinstance(test.get("result"), str)
            or test.get("result") not in allowed_results
        ):
            return jsonify({"error": "Each test must include a name and valid result."}), 400

    counts = {
        "total_tests": len(tests),
        "passed_tests": sum(test["result"] == "passed" for test in tests),
        "failed_tests": sum(test["result"] == "failed" for test in tests),
        "skipped_tests": sum(test["result"] == "skipped" for test in tests),
    }
    if any(type(data.get(field)) is not int or data[field] != count for field, count in counts.items()):
        return jsonify({"error": "Test counts do not match the individual test results."}), 400

    expected_status = "failed" if counts["failed_tests"] else "passed"
    if data.get("overall_status") != expected_status:
        return jsonify({"error": "The overall_status does not match the test results."}), 400

    report_path = Path(app.config["REPORT_PATH"])
    try:
        report_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    except OSError as exc:
        logging.exception("Failed to save report payload: %s", exc)
        return jsonify({"error": "Could not write report file."}), 500

    logging.info("Saved CI report to %s", report_path)
    return jsonify({"status": "received", "file": str(report_path)}), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5001, debug=False)
