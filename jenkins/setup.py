"""One-command bring-up of the Jenkins Controller and Agent (Windows, Linux, macOS).

    python jenkins/setup.py --reg sp23-bcs-020 --repo https://github.com/you/your-repo.git

What it does:
  1. creates .env (random admin password + report token) and puts your registration
     number into the Jenkinsfile,
  2. starts the Controller container and waits until Jenkins is ready,
  3. asks the Controller for the Agent's connection secret,
  4. starts the Agent container.
"""
import argparse
import base64
import re
import secrets
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = ROOT / ".env"


def read_env():
    values = {}
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                key, _, value = line.partition("=")
                values[key.strip()] = value.strip()
    return values


def write_env(values):
    ENV_FILE.write_text("".join(f"{k}={v}\n" for k, v in values.items()), encoding="utf-8")


def compose(*args):
    subprocess.run(["docker", "compose", *args], cwd=ROOT, check=True)


def http_get(url, user, password):
    request = urllib.request.Request(url)
    token = base64.b64encode(f"{user}:{password}".encode()).decode()
    request.add_header("Authorization", f"Basic {token}")
    with urllib.request.urlopen(request, timeout=10) as response:
        return response.read().decode()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--reg", help="registration number, e.g. sp23-bcs-020")
    parser.add_argument("--repo", help="GitHub repository URL")
    parser.add_argument("--branch", default=None)
    args = parser.parse_args()

    env = read_env()
    if args.reg:
        env["REG"] = args.reg.lower()
    if args.repo:
        env["GIT_REPO_URL"] = args.repo
    if args.branch:
        env["GIT_BRANCH"] = args.branch
    env.setdefault("GIT_BRANCH", "main")
    env.setdefault("JENKINS_ADMIN_ID", "admin")
    if not env.get("JENKINS_ADMIN_PASSWORD") or env["JENKINS_ADMIN_PASSWORD"] == "change-me":
        env["JENKINS_ADMIN_PASSWORD"] = secrets.token_urlsafe(12)
    if not env.get("REPORT_AUTH_TOKEN"):
        env["REPORT_AUTH_TOKEN"] = secrets.token_hex(32)
    env.setdefault("AGENT_SECRET", "")
    if not env.get("REG") or not env.get("GIT_REPO_URL"):
        sys.exit("Provide --reg and --repo the first time.")
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", env["REG"]):
        sys.exit("REG must be your registration number in lowercase, e.g. sp23-bcs-020")
    write_env(env)

    # Put the registration number into the Jenkinsfile label.
    jenkinsfile = ROOT / "Jenkinsfile"
    text = jenkinsfile.read_text(encoding="utf-8")
    text = re.sub(r"label '[^']*-linux'", f"label '{env['REG']}-linux'", text)
    jenkinsfile.write_text(text, encoding="utf-8")

    reg = env["REG"]
    compose("up", "-d", "--build", "controller")

    print("Waiting for Jenkins to start (first start installs plugins configuration, ~1-2 min)...")
    jnlp_url = f"http://localhost:8080/computer/{reg}-linux/jenkins-agent.jnlp"
    secret = None
    for _ in range(90):
        try:
            body = http_get(jnlp_url, env["JENKINS_ADMIN_ID"], env["JENKINS_ADMIN_PASSWORD"])
            match = re.search(r"\b([0-9a-f]{64})\b", body)
            if match:
                secret = match.group(1)
                break
        except (urllib.error.URLError, OSError):
            pass
        time.sleep(4)
    if not secret:
        sys.exit("Could not obtain the agent secret. Check: docker logs " + reg + "-jenkins-controller")

    env["AGENT_SECRET"] = secret
    write_env(env)
    compose("up", "-d", "--build", "agent")

    print("\nDone.")
    print(f"  Jenkins UI     : http://localhost:8080  (user: {env['JENKINS_ADMIN_ID']}, password in .env)")
    print(f"  Pipeline job   : {reg}-assignment-pipeline")
    print("  Start the receiver (outside Docker) with the token from .env:")
    print("    PowerShell : $env:REPORT_AUTH_TOKEN='<REPORT_AUTH_TOKEN from .env>'; python receiver.py")
    print("    bash       : REPORT_AUTH_TOKEN=<token> python3 receiver.py")


if __name__ == "__main__":
    main()
