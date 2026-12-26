import json
from pathlib import Path

import pytest

from olyder.cli import main
from olyder.report import save_report
from olyder.sdk import run
from olyder.state import RunStore


def legacy_spec(project, **extra):
    (project / "README.md").write_text("## Install\n", encoding="utf-8")
    spec = project / "olyder.json"
    spec.write_text(json.dumps({"goal": "Document installation", "checks": [
        {"id": "docs", "type": "file", "path": "README.md", "contains": "## Install"},
    ], **extra}), encoding="utf-8")
    return spec


@pytest.mark.parametrize("fields", [{}, {"schema_version": 1}])
def test_legacy_spec_still_verifies(tmp_path, fields):
    result = run(legacy_spec(tmp_path, **fields))
    assert result["status"] == "passed"
    assert result["requirement_coverage"]["docs"]["satisfied"] is True


def test_legacy_report_can_be_read_without_inventing_a_code(tmp_path, capsys):
    report = {"status": "passed", "checks": [
        {"id": "unit", "status": "pass", "type": "command", "duration_ms": 20, "details": "Legacy evidence"}
    ]}
    state = RunStore(tmp_path / ".olyder" / "runs").create({"phase": "completed", "result": report})
    assert main(["report", state["run_id"], "--workspace", str(tmp_path)]) == 0
    restored = json.loads(capsys.readouterr().out)
    assert restored == report
    files = save_report(restored, tmp_path / "rendered")
    assert "Legacy evidence" in Path(files["html"]).read_text(encoding="utf-8")
    assert "exit_code" not in json.loads(Path(files["json"]).read_text(encoding="utf-8"))["checks"][0]


def test_existing_skill_requires_explicit_upgrade(tmp_path, capsys):
    old = tmp_path / ".agents" / "skills" / "olyder" / "SKILL.md"
    old.parent.mkdir(parents=True)
    old.write_text("Old editor skill with local notes", encoding="utf-8")
    args = ["setup", "codex", "--project", str(tmp_path)]
    assert main(args) == 2
    assert "--force" in capsys.readouterr().err
    assert old.read_text(encoding="utf-8") == "Old editor skill with local notes"
    assert main([*args, "--force"]) == 0
    assert "Draft checks, get one approval" in old.read_text(encoding="utf-8")


def test_unknown_spec_version_gives_migration_guidance(tmp_path, capsys):
    spec = legacy_spec(tmp_path, schema_version=900)
    assert main(["verify", "--spec", str(spec)]) == 2
    diagnostic = capsys.readouterr().err
    assert "accepts versions 1 and 2" in diagnostic
    assert "migrate" in diagnostic


def test_legacy_checkpoint_requires_fresh_verification(tmp_path, capsys):
    store = RunStore(tmp_path / ".olyder" / "runs")
    state = store.create({"phase": "completed", "checker_sha256": "old-checker-identity"})
    assert main(["resume", state["run_id"], "--workspace", str(tmp_path)]) == 1
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "blocked"
    assert "start fresh verification" in result["verifier_note"]
