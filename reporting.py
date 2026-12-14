import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

# Hosts for which plain HTTP is acceptable (the receiver runs on the student's own
# machine and is reached from the Jenkins Agent container through host.docker.internal).
LOCAL_HTTP_HOSTS = {"localhost", "127.0.0.1", "host.docker.internal"}


def parse_junit_results(junit_path):
    root = ET.parse(junit_path).getroot()
    test_cases = [root] if root.tag == "testcase" else root.findall(".//testcase")
    tests = []

    for case in test_cases:
        failure = case.find("failure")
        error = case.find("error")
        skipped = case.find("skipped")

        if failure is not None or error is not None:
            result = "failed"
            failure_element = failure if failure is not None else error
            failure_message = failure_element.get("message") or failure_element.text
        elif skipped is not None:
            result = "skipped"
            failure_message = None
        else:
            result = "passed"
            failure_message = None

        tests.append(
            {
                "classname": case.get("classname"),
                "name": case.get("name", "unnamed test"),
                "result": result,
                "failure_message": failure_message,
            }
        )

    passed_tests = sum(test["result"] == "passed" for test in tests)
    failed_tests = sum(test["result"] == "failed" for test in tests)
    skipped_tests = sum(test["result"] == "skipped" for test in tests)
    return {
        "tests": tests,
        "total_tests": len(tests),
        "passed_tests": passed_tests,
        "failed_tests": failed_tests,
        "skipped_tests": skipped_tests,
        "overall_status": "failed" if failed_tests else "passed",
    }


def _first(environ, *names):
    """Return the first non-empty environment value among `names`."""
    for name in names:
        value = environ.get(name)
        if value:
            return value
    return None


def _repository_from_url(url):
    """https://github.com/owner/repo.git -> owner/repo"""
    if not url:
        return None
    path = url.split(":", 1)[1] if url.startswith("git@") else urlsplit(url).path
    path = path.strip("/")
    return path[:-4] if path.endswith(".git") else path


def validate_receiver_url(url):
    parts = urlsplit(url)
    if parts.scheme not in {"http", "https"} or not parts.netloc:
        raise ValueError("REPORT_RECEIVER_URL must be an absolute HTTP(S) URL.")
    if parts.scheme == "http" and parts.hostname not in LOCAL_HTTP_HOSTS:
        raise ValueError(
            "REPORT_RECEIVER_URL must use HTTPS unless it points to localhost or host.docker.internal."
        )


def build_report(junit_path, environ):
    """Build the JSON report. Reads Jenkins variables, falling back to GitHub Actions ones."""
    metadata = {
        "repository": _first(environ, "GITHUB_REPOSITORY") or _repository_from_url(environ.get("GIT_URL")),
        "branch": _first(environ, "GITHUB_REF_NAME", "BRANCH_NAME", "GIT_BRANCH"),
        "commit_sha": _first(environ, "GITHUB_SHA", "GIT_COMMIT"),
        "run_id": _first(environ, "GITHUB_RUN_ID", "BUILD_TAG", "BUILD_NUMBER"),
    }
    missing = [key for key, value in metadata.items() if not value]
    if not environ.get("REPORT_RECEIVER_URL"):
        missing.append("REPORT_RECEIVER_URL")
    if not environ.get("REPORT_AUTH_TOKEN"):
        missing.append("REPORT_AUTH_TOKEN")
    if missing:
        raise ValueError(f"Missing required report configuration: {', '.join(missing)}")
    validate_receiver_url(environ["REPORT_RECEIVER_URL"])

    report = dict(metadata)
    report["timestamp"] = datetime.now(timezone.utc).isoformat()
    # Extra Jenkins evidence (the receiver accepts additional fields).
    for key, name in (("job_name", "JOB_NAME"), ("build_number", "BUILD_NUMBER"), ("agent_name", "NODE_NAME")):
        if environ.get(name):
            report[key] = environ[name]
    report.update(parse_junit_results(Path(junit_path)))
    return report
