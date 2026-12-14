from datetime import datetime

from reporting import build_report, parse_junit_results


def test_parse_junit_results_counts_passed_failed_and_skipped(tmp_path):
    junit_file = tmp_path / "results.xml"
    junit_file.write_text(
        """<testsuite>
          <testcase classname="test_sample" name="test_pass" />
          <testcase classname="test_sample" name="test_fail">
            <failure message="assertion failed" />
          </testcase>
          <testcase classname="test_sample" name="test_skip">
            <skipped message="not applicable" />
          </testcase>
          <testcase classname="test_sample" name="test_error">
            <error message="setup error" />
          </testcase>
        </testsuite>""",
        encoding="utf-8",
    )

    report = parse_junit_results(junit_file)

    assert [test["result"] for test in report["tests"]] == [
        "passed",
        "failed",
        "skipped",
        "failed",
    ]
    assert report["total_tests"] == 4
    assert report["passed_tests"] == 1
    assert report["failed_tests"] == 2
    assert report["skipped_tests"] == 1
    assert report["overall_status"] == "failed"


def test_build_report_contains_required_ci_metadata_and_actual_test_results(tmp_path):
    junit_file = tmp_path / "results.xml"
    junit_file.write_text(
        '<testsuite><testcase classname="test_app" name="test_valid" /></testsuite>',
        encoding="utf-8",
    )
    environment = {
        "GITHUB_REPOSITORY": "owner/project",
        "GITHUB_REF_NAME": "feature/reporting",
        "GITHUB_SHA": "0123456789abcdef",
        "GITHUB_RUN_ID": "12345",
        "REPORT_RECEIVER_URL": "https://example.ngrok.app/report",
        "REPORT_AUTH_TOKEN": "test-token",
    }

    report = build_report(junit_file, environment)

    assert report["repository"] == "owner/project"
    assert report["branch"] == "feature/reporting"
    assert report["commit_sha"] == "0123456789abcdef"
    assert report["run_id"] == "12345"
    assert datetime.fromisoformat(report["timestamp"]).utcoffset().total_seconds() == 0
    assert report["tests"][0]["name"] == "test_valid"
    assert report["tests"][0]["result"] == "passed"
    assert report["total_tests"] == 1
    assert report["passed_tests"] == 1
    assert report["failed_tests"] == 0
    assert report["skipped_tests"] == 0


def test_build_report_requires_receiver_secrets(tmp_path):
    junit_file = tmp_path / "results.xml"
    junit_file.write_text("<testsuite />", encoding="utf-8")

    try:
        build_report(junit_file, {})
    except ValueError as exc:
        assert "REPORT_RECEIVER_URL" in str(exc)
        assert "REPORT_AUTH_TOKEN" in str(exc)
    else:
        raise AssertionError("Missing receiver secrets must be reported.")


def _base_env(url):
    return {
        "GITHUB_REPOSITORY": "owner/project",
        "GITHUB_REF_NAME": "main",
        "GITHUB_SHA": "0123456789abcdef",
        "GITHUB_RUN_ID": "12345",
        "REPORT_RECEIVER_URL": url,
        "REPORT_AUTH_TOKEN": "test-token",
    }


def test_build_report_rejects_remote_http_receiver_url(tmp_path):
    junit_file = tmp_path / "results.xml"
    junit_file.write_text("<testsuite />", encoding="utf-8")

    try:
        build_report(junit_file, _base_env("http://example.ngrok.app/report"))
    except ValueError as exc:
        assert "HTTPS" in str(exc)
    else:
        raise AssertionError("The bearer token must not be sent over plain HTTP to a remote host.")


def test_build_report_allows_http_to_host_docker_internal(tmp_path):
    junit_file = tmp_path / "results.xml"
    junit_file.write_text("<testsuite />", encoding="utf-8")

    report = build_report(junit_file, _base_env("http://host.docker.internal:5001/report"))

    assert report["overall_status"] == "passed"


def test_build_report_reads_jenkins_environment(tmp_path):
    junit_file = tmp_path / "results.xml"
    junit_file.write_text(
        '<testsuite><testcase classname="t" name="a"><failure message="boom" /></testcase></testsuite>',
        encoding="utf-8",
    )
    environment = {
        "GIT_URL": "https://github.com/student/portal.git",
        "GIT_BRANCH": "origin/main",
        "GIT_COMMIT": "abcdef0123456789",
        "BUILD_TAG": "jenkins-sp23-bcs-020-assignment-pipeline-7",
        "BUILD_NUMBER": "7",
        "JOB_NAME": "sp23-bcs-020-assignment-pipeline",
        "NODE_NAME": "sp23-bcs-020-linux",
        "REPORT_RECEIVER_URL": "http://host.docker.internal:5001/report",
        "REPORT_AUTH_TOKEN": "test-token",
    }

    report = build_report(junit_file, environment)

    assert report["repository"] == "student/portal"
    assert report["commit_sha"] == "abcdef0123456789"
    assert report["run_id"] == "jenkins-sp23-bcs-020-assignment-pipeline-7"
    assert report["agent_name"] == "sp23-bcs-020-linux"
    assert report["failed_tests"] == 1
    assert report["overall_status"] == "failed"
