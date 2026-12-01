"""
Hand over to a fresh run of the same workflow.

GitHub jobs are capped at 6 hours and GitHub's own schedule (cron) can start
runs many hours late, so the live jobs don't rely on later timers: when a run
nears its time limit during (or before) the trading day it starts its own
replacement through the GitHub API, then exits.
"""
import os

import requests


def dispatch_next(workflow: str, ref: str = "main") -> bool:
    token, repo = os.getenv("GITHUB_TOKEN"), os.getenv("GITHUB_REPOSITORY")
    if not token or not repo:
        print("[handover] not on GitHub Actions – no new run started")
        return False
    for attempt in range(3):
        try:
            r = requests.post(f"https://api.github.com/repos/{repo}/actions/workflows/{workflow}/dispatches",
                              json={"ref": ref}, timeout=20,
                              headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"})
            if r.status_code == 204:
                print(f"[handover] started a new {workflow} run")
                return True
            print(f"[handover] GitHub answered {r.status_code}: {r.text[:200]}")
        except Exception as e:  # noqa: BLE001
            print(f"[handover] attempt {attempt + 1} failed: {e}")
    return False
