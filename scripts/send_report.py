"""Stage 7 - Send Report: POST the generated JSON report to the local receiver."""
import json
import os
import sys
from pathlib import Path

import requests

from reporting import validate_receiver_url


def main():
    report_file = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("reports/pytest-report.json")
    url = os.environ["REPORT_RECEIVER_URL"]
    validate_receiver_url(url)

    payload = json.loads(report_file.read_text(encoding="utf-8"))
    response = requests.post(
        url,
        json=payload,
        headers={"Authorization": f"Bearer {os.environ['REPORT_AUTH_TOKEN']}"},
        timeout=15,
    )
    response.raise_for_status()
    print(f"Report delivered to {url}: HTTP {response.status_code} ({payload['overall_status']})")


if __name__ == "__main__":
    main()
