# Assignment Submission Portal – Jenkins CI (CSC418, Assignment 3)

Flask portal (name, registration number, assignment title, submission URL → validated and stored in SQLite)
with automated tests and a **Jenkins Controller/Agent** CI pipeline running in Docker. Each build generates a
JSON test report, archives it in Jenkins and posts it to a local report receiver.

```
GitHub ──push──▶ Jenkins Controller (0 executors: schedules, queues, keeps history)
                      │  WebSocket
                      ▼
                 Jenkins Agent (label <reg>-linux, 2 executors, own workspace volume)
                      │  HTTP POST  http://host.docker.internal:5001/report
                      ▼
                 receiver.py on your PC (outside Docker, 0.0.0.0:5001) ──▶ test-report.json
```

## Naming (replace `sp23-bcs-020` with your own registration number, lowercase)

| Component | Name |
|---|---|
| Controller container | `sp23-bcs-020-jenkins-controller` |
| Agent container | `sp23-bcs-020-jenkins-agent` |
| Agent node name / label | `sp23-bcs-020-linux` |
| Pipeline job | `sp23-bcs-020-assignment-pipeline` |
| Volumes | `sp23-bcs-020-jenkins-home`, `sp23-bcs-020-agent-workspace` |
| Network | `sp23-bcs-020-jenkins-network` |

All of these are derived from `REG` in `.env`, so you only set it once.

## Setup

Prerequisites: Docker Desktop (WSL 2) or Docker Engine + Compose v2, Python 3.12, Git, a GitHub account.

1. **GitHub repo** – create an empty repo, then from this folder:
   ```
   git init -b main && git add -A && git commit -m "Initial portal with Jenkins pipeline"
   git remote add origin https://github.com/<you>/<repo>.git && git push -u origin main
   ```
   (Use a public repo, or add a GitHub credential to Jenkins for a private one.)
2. **Start Jenkins** (builds both images, configures everything through Configuration-as-Code, fetches the
   agent secret, starts the agent):
   ```
   python jenkins/setup.py --reg sp23-bcs-020 --repo https://github.com/<you>/<repo>.git
   git add Jenkinsfile && git commit -m "Set agent label" && git push
   ```
   Open http://localhost:8080 (user `admin`, password is in `.env`).
3. **Start the receiver on your PC, outside Docker, before running the pipeline** (token = `REPORT_AUTH_TOKEN` from `.env`):
   ```
   # PowerShell
   python -m venv .venv; .\.venv\Scripts\pip install -r requirements.txt
   $env:REPORT_AUTH_TOKEN = '<token>'; .\.venv\Scripts\python receiver.py
   ```
   It listens on `0.0.0.0:5001`; reports are saved to `test-report.json`. Allow Python through Windows Firewall if asked.
4. **Run the pipeline** – push a commit (SCM polling every ~2 min) or click *Build Now*.

Run locally without Jenkins: `pip install -r requirements.txt && pytest tests -q`, `python portal_app.py` → http://127.0.0.1:5000.

## Pipeline (`Jenkinsfile`)

Runs on the agent label; stages: **Checkout → Environment Check → Install Dependencies → Test → Generate Report →
Archive Artifacts → Send Report**. A failing test marks the build FAILED (`catchError`) but the report is still
generated, archived and sent. The JSON report (`reports/pytest-report.json`) is built from the real pytest JUnit XML
and contains total/passed/failed/skipped counts, per-test results, repo, branch, commit, build and agent name.
Trigger: `pollSCM('H/2 * * * *')` (for a webhook instead: `ngrok http 8080`, add a GitHub webhook to
`<ngrok-url>/github-webhook/`, and use `githubPush()`).

Required tests (`tests/test_app.py`): valid submission saved; missing registration number rejected; invalid URL rejected and not saved.

## Demonstration commands (Tasks 5 and 6)

Replace `REG` with your registration number.

```
docker ps --filter name=REG                                    # 1. separate containers
# 2. Manage Jenkins → Nodes → Built-In Node → Configure: "Number of executors" = 0
# 3. Manage Jenkins → Nodes → REG-linux shows "In sync" / connected
# 4/5. Build Now; console shows "Running on REG-linux"; then:
docker exec REG-jenkins-agent ls /home/jenkins/agent/workspace/REG-assignment-pipeline
# 6. Build page → "Build Artifacts"; build history stays in the job page
docker stop REG-jenkins-agent                                  # 7. controller keeps running
# 8. Build Now → build sits in the queue ("waiting for next available executor")
docker start REG-jenkins-agent                                 # 9. queued build runs
docker stats REG-jenkins-controller REG-jenkins-agent          # 10. CPU/memory vs the limits
docker inspect REG-jenkins-controller --format "{{.HostConfig.NanoCpus}} {{.HostConfig.Memory}}"
```

Task 6 workflow: push working code → green build; `python scripts/demo_defect.py inject`, commit, push → red build
and the receiver's `test-report.json` shows `"overall_status": "failed"`; `python scripts/demo_defect.py fix`, commit,
push → green build and an updated `test-report.json`.

## Troubleshooting

* Agent offline: `docker logs REG-jenkins-agent`; re-run `python jenkins/setup.py` to refresh the secret.
* `Send Report` fails: receiver not running, token mismatch with `.env`, or firewall blocking port 5001.
* Reset everything: `docker compose down -v` (deletes the volumes and all build history).
* Secrets live in `.env` (git-ignored); never commit it.
