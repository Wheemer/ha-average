"""Keep repository policy and CI aligned with the renamed primary branch."""

from pathlib import Path

import yaml

ROOT = Path(__file__).parents[1]


def test_repository_default_and_protection_use_main():
    """Do not allow settings automation to recreate the obsolete branch policy."""
    settings = yaml.safe_load((ROOT / ".github/settings.yml").read_text())
    assert settings["repository"]["default_branch"] == "main"
    assert settings["repository"]["delete_branch_on_merge"] is True
    assert [branch["name"] for branch in settings["branches"]] == ["main"]
    protection = settings["branches"][0]["protection"]
    assert protection["required_status_checks"]["strict"] is True
    assert len(protection["required_status_checks"]["contexts"]) == 8
    assert protection["enforce_admins"] is True
    assert protection["required_conversation_resolution"] is True


def test_branch_filtered_workflows_target_main():
    """Push and PR branch filters must follow the repository's default branch."""
    filtered = []
    for path in (ROOT / ".github/workflows").glob("*.yml"):
        workflow = yaml.safe_load(path.read_text())
        triggers = workflow.get("on", workflow.get(True, {}))
        if not isinstance(triggers, dict):
            continue
        for trigger in ("push", "pull_request", "pull_request_target"):
            options = triggers.get(trigger)
            if isinstance(options, dict) and "branches" in options:
                assert options["branches"] == ["main"], (path.name, trigger)
                filtered.append(path.name)
    assert set(filtered) == {
        "codeql-analysis.yml",
        "dependency-review.yml",
        "dependency-submission.yml",
        "py-test.yml",
        "validate.yml",
    }
