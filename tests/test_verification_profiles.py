"""Profiles must never bypass acceptance or claim unobserved evidence."""
import json

import pytest

from olyder.cli import main
from olyder.config import ConfigError, load_spec
from olyder.engine import verify_once
from olyder.profiles import plan_profiles, select_profile_checks


def _spec(tmp_path, *, profiles=None):
    raw = {
        "schema_version": 2,
        "goal": "Verify functional and security requirements",
        "checks": [
            {"id": "feature", "type": "file", "path": "app.txt",
             "contains": "works", "paths": ["app.txt"]},
            {"id": "security", "type": "file", "path": "policy.txt",
             "contains": "deny", "paths": ["policy.txt"]},
            {"id": "regression", "type": "file", "path": "legacy.txt",
             "contains": "stable", "paths": ["legacy.txt"]},
        ],
        "requirements": [
            {"id": "functional", "text": "Feature works", "acceptance_check_ids": ["feature"]},
            {"id": "access", "text": "Policy exists", "acceptance_check_ids": ["security"]},
            {"id": "old", "text": "Legacy preserved", "acceptance_check_ids": ["regression"]},
        ],
        "verification_profiles": profiles if profiles is not None else {
            "codebase": {"requirement_ids": ["functional", "old"], "always_run": False},
            "security": {"requirement_ids": ["access"]},
        },
    }
    for name, value in [("app.txt", "works"), ("policy.txt", "deny"), ("legacy.txt", "stable")]:
        (tmp_path / name).write_text(value, encoding="utf-8")
    path = tmp_path / "olyder.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    return path


@pytest.mark.parametrize("profiles", [
    {}, [], {"bad name": {"requirement_ids": ["access"]}},
    {"security": {"requirement_ids": ["unknown"]}},
    {"security": {"requirement_ids": ["access", "access"]}},
    {"security": {"requirement_ids": []}},
    {"security": {"requirement_ids": [1]}},
    {"security": {"requirement_ids": ["access"], "always_run": 1}},
    {"security": {"requirement_ids": ["access"], "allow_exec": True}},
])
def test_rejects_invalid_profiles(tmp_path, profiles):
    with pytest.raises(ConfigError):
        load_spec(_spec(tmp_path, profiles=profiles))


def test_adaptive_preview_and_safe_fallback(tmp_path):
    spec = load_spec(_spec(tmp_path))
    selection = plan_profiles(spec, changed_paths=["app.txt"])
    assert selection["status"] == "planned_not_verified"
    assert selection["verification_performed"] is False
    assert selection["selected_checks"] == ["feature", "security"]
    assert selection["final_required_checks"] == ["feature", "regression", "security"]
    assert selection["always_run_checks"] == ["security"]
    assert selection["unassigned_requirements"] == []
    chosen, _ = select_profile_checks(spec, {"app.txt"}, {"regression"})
    assert chosen == {"feature", "security", "regression"}
    assert plan_profiles(spec, changed_paths=["unknown.txt"])["selected_checks"] == selection["final_required_checks"]
    assert plan_profiles(spec)["selected_checks"] == selection["final_required_checks"]
    with pytest.raises(ConfigError):
        plan_profiles(spec, changed_paths=["../outside"])
    with pytest.raises(ConfigError):
        plan_profiles(spec, failed_check_ids=["unknown"])


def test_partial_pass_cannot_approve_full_contract(tmp_path):
    spec = load_spec(_spec(tmp_path))
    partial = verify_once(spec, only={"feature", "security"})
    assert partial["status"] == "needs_review"
    assert not partial["full_suite_selected"]
    evidence = partial["verification_profile_evidence"]
    assert evidence["codebase"]["evidence_status"] == "needs_review"
    assert evidence["codebase"]["missing_check_ids"] == ["regression"]
    assert evidence["security"]["evidence_status"] == "passed"
    assert evidence["security"]["approval_authority"] is False
    (tmp_path / "legacy.txt").write_text("broken", encoding="utf-8")
    assert verify_once(spec)["status"] == "failed"
    (tmp_path / "legacy.txt").write_text("stable", encoding="utf-8")
    assert verify_once(spec)["status"] == "passed"


def test_security_failure_and_unmapped_requirement(tmp_path):
    path = _spec(tmp_path)
    raw = json.loads(path.read_text(encoding="utf-8"))
    raw["requirements"].append({"id": "feasibility", "text": "Manual assessment needed",
                                "acceptance_check_ids": []})
    raw["verification_profiles"]["ideation"] = {"requirement_ids": ["feasibility"]}
    path.write_text(json.dumps(raw), encoding="utf-8")
    spec = load_spec(path)
    (tmp_path / "policy.txt").write_text("allow", encoding="utf-8")
    result = verify_once(spec)
    assert result["status"] == "failed"
    assert result["verification_profile_evidence"]["security"]["evidence_status"] == "failed"
    assert result["verification_profile_evidence"]["ideation"]["evidence_status"] == "needs_review"
    (tmp_path / "policy.txt").write_text("deny", encoding="utf-8")
    assert verify_once(spec)["status"] == "needs_review"


def test_profiles_do_not_grant_execution(tmp_path):
    path = _spec(tmp_path)
    raw = json.loads(path.read_text(encoding="utf-8"))
    raw["checks"][1] = {"id": "security", "type": "command", "argv": ["not-authorized"],
                         "paths": ["policy.txt"]}
    path.write_text(json.dumps(raw), encoding="utf-8")
    result = verify_once(load_spec(path))
    assert result["status"] == "blocked"
    assert result["verification_profile_evidence"]["security"]["evidence_status"] == "blocked"


def test_cli_preview_is_read_only(tmp_path, capsys):
    path = _spec(tmp_path)
    assert main(["profile-plan", "--spec", str(path), "--changed-path", "app.txt"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["selected_checks"] == ["feature", "security"]
    assert not (tmp_path / ".olyder").exists()
    assert main(["profile-plan", "--spec", str(path), "--changed-path", "../outside"]) == 2


def test_legacy_spec_unchanged(tmp_path):
    path = _spec(tmp_path)
    raw = json.loads(path.read_text(encoding="utf-8"))
    del raw["verification_profiles"]
    path.write_text(json.dumps(raw), encoding="utf-8")
    result = verify_once(load_spec(path))
    assert result["status"] == "passed"
    assert "verification_profile_evidence" not in result
