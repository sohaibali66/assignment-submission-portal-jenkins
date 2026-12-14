"""Stage 5 - Generate Report: JUnit XML (real pytest output) -> JSON report."""
import json
import os
import sys
from pathlib import Path

from reporting import build_report


def main():
    junit_file = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("reports/pytest-results.xml")
    output_file = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("reports/pytest-report.json")

    if not junit_file.exists():
        raise FileNotFoundError(f"JUnit XML file not found: {junit_file}")

    payload = build_report(junit_file, os.environ)
    output_file.parent.mkdir(parents=True, exist_ok=True)
    output_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(
        f"Report written to {output_file}: total={payload['total_tests']} "
        f"passed={payload['passed_tests']} failed={payload['failed_tests']} "
        f"status={payload['overall_status']}"
    )


if __name__ == "__main__":
    main()
