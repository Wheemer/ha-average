"""Keep repository housekeeping from notifying old pull request participants."""

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def test_inactive_locking_only_processes_issues():
    """Closed PR history must not generate auto-lock comments or locking events."""
    workflow = yaml.safe_load((ROOT / ".github/workflows/issue-lock.yml").read_text())
    job = workflow["jobs"]["lock"]
    settings = job["steps"][0]["with"]
    assert settings["process-only"] == "issues"
    assert not any(key.startswith("pr-") for key in settings)
    assert "pull-requests" not in job["permissions"]


def test_no_response_workflow_does_not_expire_pull_requests():
    """Waiting-for-feedback cleanup is for issues, never active pull requests."""
    workflow = yaml.safe_load((ROOT / ".github/workflows/no-response.yml").read_text())
    settings = workflow["jobs"]["feedback"]["steps"][0]["with"]
    assert settings["days-before-pr-stale"] == -1
    assert settings["days-before-pr-close"] == -1
