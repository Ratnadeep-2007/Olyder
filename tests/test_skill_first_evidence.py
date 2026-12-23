"""Skill-first flow: raw exit-code evidence and draft-then-approve skill text."""
import sys
from pathlib import Path

from olyder.checks import run_checks
from olyder.report import save_report

REPO = Path(__file__).resolve().parents[1]


def test_command_check_records_raw_exit_code(tmp_path):
    checks = [{
        "id": "unit-tests", "type": "command",
        "argv": [sys.executable, "-c", "print('raw-stdout-marker'); raise SystemExit(3)"],
        "exit_code": 3,
    }]
    [result] = run_checks(checks, tmp_path, allow_exec=True)
    assert result.status == "pass"
    assert result.exit_code == 3
    assert result.json()["exit_code"] == 3
    assert "raw-stdout-marker" in result.details


def test_file_check_has_no_exit_code(tmp_path):
    (tmp_path / "README.md").write_text("## Install\n")
    checks = [{"id": "docs", "type": "file", "path": "README.md", "contains": "## Install"}]
    [result] = run_checks(checks, tmp_path)
    assert result.status == "pass"
    assert result.exit_code is None


def test_reports_surface_exit_code_and_raw_output(tmp_path):
    report = {
        "goal": "evidence", "status": "failed", "spec_sha256": "x", "attempts": 1,
        "checks": [{
            "id": "unit-tests", "status": "fail", "type": "command",
            "duration_ms": 12, "exit_code": 1,
            "details": "Exit 1; output condition not configured; tail: line-one\nFAILED test_cart - assert 100 == 75",
        }],
        "metrics": {}, "budget": {}, "sources": [],
    }
    paths = save_report(report, tmp_path / "out")
    md = Path(paths["markdown"]).read_text()
    assert "exit code 1" in md
    # Raw multi-line output survives in Markdown, not flattened/truncated.
    assert "FAILED test_cart - assert 100 == 75" in md
    assert "line-one\n" in md
    html = Path(paths["html"]).read_text()
    assert "<th>Exit code</th>" in html
    assert "FAILED test_cart" in html


def test_skill_instructs_draft_then_one_approval():
    skill = (REPO / "skills/olyder/SKILL.md").read_text()
    bundled = (REPO / "src/olyder/data/SKILL.md").read_text()
    assert skill == bundled
    assert "Draft checks, get one approval" in skill
    assert "should not have to hand-write" in skill
    assert "raw exit code" in skill
