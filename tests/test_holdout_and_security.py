"""Tests for holdout checks, nested pytest protection, and security scanner checks."""
from __future__ import annotations

import json
import os
import stat
import sys
from pathlib import Path

import pytest

from olyder import coordination as tasks
from olyder.checks import run_checks
from olyder.config import ConfigError, load_spec
from olyder.engine import plan, verify_once
from olyder.integrity import changed, snapshot
from olyder.mcp import _redact_holdout_view
from olyder.sdk import Permissions, run
from olyder.workspace import ProtectedWorkspace, WorkspaceViolation


KEY = "controller-holdout-test-key-with-sufficient-length"


def _make_fake_scanner(directory: Path, name: str, script_body: str) -> str:
    """Create a cross-platform fake scanner executable (no external tool required)."""
    py_file = directory / f"{name}_impl.py"
    py_file.write_text(script_body, encoding="utf-8")
    if os.name == "nt":
        wrapper = directory / f"{name}.cmd"
        wrapper.write_text(
            f'@echo off\r\n"{sys.executable}" "{py_file}" %*\r\n',
            encoding="utf-8",
        )
        return str(wrapper)
    wrapper = directory / name
    wrapper.write_text(f"#!{sys.executable}\n{script_body}", encoding="utf-8")
    wrapper.chmod(wrapper.stat().st_mode | stat.S_IXUSR)
    return str(wrapper)


# --- Holdout validation, isolation & feedback redaction ---


@pytest.mark.parametrize("visibility", ["hidden", True, 1, None, ""])
def test_reject_invalid_visibility(tmp_path, visibility):
    spec = tmp_path / "olyder.json"
    spec.write_text(json.dumps({
        "goal": "g",
        "checks": [{"id": "c1", "type": "file", "path": "a.py", "visibility": visibility}],
    }))
    with pytest.raises(ConfigError):
        load_spec(spec)


@pytest.mark.parametrize("category", ["", "bad category", "a" * 65, 123])
def test_reject_invalid_category(tmp_path, category):
    spec = tmp_path / "olyder.json"
    spec.write_text(json.dumps({
        "goal": "g",
        "checks": [{"id": "c1", "type": "file", "path": "a.py", "category": category}],
    }))
    with pytest.raises(ConfigError):
        load_spec(spec)


def test_holdout_script_and_module_stripped_from_builder(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (project / "app.py").write_text("def solve(x): return 1\n")
    (project / "hidden_oracle.py").write_text("assert False, 'SECRET_EXPECTED_999'\n")
    (project / "pkg").mkdir()
    (project / "pkg" / "__init__.py").write_text("")
    (project / "pkg" / "secret_mod.py").write_text("assert True\n")
    spec_path = project / "olyder.json"
    spec_path.write_text(json.dumps({
        "goal": "Generalize solve",
        "checks": [
            {"id": "pub", "type": "command", "argv": [sys.executable, "-c", "from app import solve; assert solve(1) == 1"]},
            {"id": "hid-script", "type": "command", "visibility": "holdout", "category": "edge_case",
             "argv": [sys.executable, "hidden_oracle.py"]},
            {"id": "hid-mod", "type": "command", "visibility": "holdout", "category": "regression",
             "argv": [sys.executable, "-m", "pkg.secret_mod"]},
        ],
    }))
    spec = load_spec(spec_path)
    ws = ProtectedWorkspace(spec, tmp_path / "state")
    assert not (ws.builder / "hidden_oracle.py").exists()
    assert not (ws.builder / "pkg" / "secret_mod.py").exists()
    assert (ws.builder / "app.py").exists()
    assert (ws.builder / "pkg" / "__init__.py").exists()
    harness = ws.harness()
    assert (harness / "hidden_oracle.py").exists()
    assert (harness / "pkg" / "secret_mod.py").exists()
    # Builder cannot plant a spoofed holdout script either.
    (ws.builder / "hidden_oracle.py").write_text("pass\n")
    with pytest.raises(WorkspaceViolation):
        ws.harness()


def test_sdk_run_blocks_false_completion_and_redacts_holdout_feedback(tmp_path):
    (tmp_path / "app.py").write_text("def double(n): return 4\n")
    (tmp_path / "hidden_oracle.py").write_text(
        "from app import double\n"
        "assert double(7) == 14, 'SECRET_HOLDOUT_EXPECTATION_14'\n"
    )
    capture_log = tmp_path / "captured_prompts.jsonl"
    builder_script = tmp_path / "fake_builder.py"
    builder_script.write_text(
        "import json, sys\n"
        "from pathlib import Path\n"
        f"Path({str(capture_log)!r}).open('a', encoding='utf-8').write(sys.argv[1] + '\\n')\n",
        encoding="utf-8",
    )
    spec_path = tmp_path / "olyder.json"
    spec_path.write_text(json.dumps({
        "schema_version": 2,
        "goal": "Implement double(n)",
        "requirements": [
            {"id": "public-req", "text": "double(2) == 4", "acceptance_check_ids": ["pub"]},
            {"id": "secret-req", "text": "SECRET_REQ_TEXT", "acceptance_check_ids": ["secret-check-id"]},
        ],
        "checks": [
            {"id": "pub", "type": "command", "argv": [sys.executable, "-c", "from app import double; assert double(2) == 4"]},
            {"id": "secret-check-id", "type": "command", "visibility": "holdout", "category": "edge_case",
             "argv": [sys.executable, "hidden_oracle.py"]},
        ],
        "builder": {"argv": [sys.executable, str(builder_script), "{prompt}"]},
        "limits": {"max_iterations": 2},
    }))
    result = run(spec_path, permissions=Permissions(allow_exec=True, execute_builder=True, unsafe_host=True))
    assert result["status"] == "failed"
    assert result["attempts"] == 2

    # Controller report retains holdout details and labels them clearly.
    md_text = Path(result["paths"]["markdown"]).read_text(encoding="utf-8")
    html_text = Path(result["paths"]["html"]).read_text(encoding="utf-8")
    assert "[HOLDOUT]" in md_text
    assert "[holdout]" in html_text
    assert "SECRET_HOLDOUT_EXPECTATION_14" in html_text

    # Builder prompts NEVER see holdout ID, file, requirement text, or assertion details.
    prompts = [json.loads(line) for line in capture_log.read_text(encoding="utf-8").splitlines()]
    assert len(prompts) == 2
    for prompt in prompts:
        serialized = json.dumps(prompt)
        assert "secret-check-id" not in serialized
        assert "hidden_oracle.py" not in serialized
        assert "SECRET_REQ_TEXT" not in serialized
        assert "SECRET_HOLDOUT_EXPECTATION_14" not in serialized
    second_feedback = json.loads(prompts[1]["feedback_untrusted"])
    assert second_feedback["repair"] == []
    assert second_feedback["holdout_failures"] == 1
    assert second_feedback["holdout_categories"] == ["edge_case"]
    assert "holdout_hint" in second_feedback


def test_plan_and_coordination_and_mcp_redact_holdout(tmp_path):
    (tmp_path / "app.py").write_text("def solve(x): return 1\n")
    (tmp_path / "oracle_hidden.py").write_text(
        "from app import solve\nassert solve(5) == 10, 'DO_NOT_LEAK_10'\n"
    )
    spec_path = tmp_path / "olyder.json"
    spec_path.write_text(json.dumps({
        "schema_version": 2,
        "goal": "Implement solve",
        "requirements": [
            {"id": "pub-r", "text": "solve(1) == 1", "acceptance_check_ids": ["pub"]},
            {"id": "hid-r", "text": "DO_NOT_LEAK_REQ", "acceptance_check_ids": ["hid-id"]},
        ],
        "checks": [
            {"id": "pub", "type": "command", "argv": [sys.executable, "-c", "from app import solve; assert solve(1) == 1"]},
            {"id": "hid-id", "type": "command", "visibility": "holdout", "category": "security",
             "argv": [sys.executable, "oracle_hidden.py"]},
        ],
    }))
    spec = load_spec(spec_path)
    p = plan(spec)
    assert [t["id"] for t in p["tasks"]] == ["pub"]
    assert p["holdout_check_count"] == 1
    assert "hid-id" not in json.dumps(p)

    opened = tasks.open_task(spec_path, agent_id="builder-a", controller_key=KEY)
    assert "hid-id" not in json.dumps(opened["task_plan"])
    tasks.submit_task(tmp_path, opened["run_id"], opened["proposal_revision"], agent_id="builder-a")
    verified = tasks.verify_task(tmp_path, opened["run_id"], controller_key=KEY,
                                 permissions=Permissions(allow_exec=True))
    assert verified["phase"] == "repair_required"
    repair_json = json.dumps(verified["repair"])
    assert verified["repair"]["findings"] == []
    assert verified["repair"]["holdout_summary"]["failed_count"] == 1
    assert verified["repair"]["holdout_summary"]["categories"] == ["security"]
    assert "hid-id" not in repair_json
    assert "DO_NOT_LEAK_10" not in repair_json
    assert "DO_NOT_LEAK_REQ" not in repair_json

    mcp_view = _redact_holdout_view(verified)
    mcp_json = json.dumps(mcp_view)
    assert "hid-id" not in mcp_json
    assert "DO_NOT_LEAK_10" not in mcp_json
    assert "hid-r" not in mcp_json
    assert "paths" not in mcp_view["result"]


# --- Nested pytest config protection ---


@pytest.mark.parametrize("rel", ["sub/pytest.ini", "sub/.pytest.ini", "sub/pytest.toml", "sub/.pytest.toml", "sub/conftest.py"])
def test_nested_pytest_config_blocked_when_pytest_active(tmp_path, rel):
    project = tmp_path / "project"
    project.mkdir()
    (project / "app.py").write_text("x = 1\n")
    (project / "tests").mkdir()
    (project / "tests" / "test_app.py").write_text("def test_ok(): assert True\n")
    spec_path = project / "olyder.json"
    spec_path.write_text(json.dumps({
        "goal": "Run pytest",
        "checks": [{"id": "pt", "type": "command", "argv": [sys.executable, "-m", "pytest", "-q"]}],
    }))
    spec = load_spec(spec_path)
    base = snapshot(spec)
    ws = ProtectedWorkspace(spec, tmp_path / "state")
    target_builder = ws.builder / rel
    target_builder.parent.mkdir(parents=True, exist_ok=True)
    target_builder.write_text("[pytest]\naddopts = -k nothing\n")
    with pytest.raises(WorkspaceViolation):
        ws.harness()

    target_root = project / rel
    target_root.parent.mkdir(parents=True, exist_ok=True)
    target_root.write_text("[pytest]\naddopts = -k nothing\n")
    assert Path(rel).as_posix() in [p.replace("\\", "/") for p in changed(spec, base)]


# --- Fail-closed structured security scanner checks ---


@pytest.mark.parametrize("bad_spec", [
    {"id": "s", "type": "security", "tool": "unknown-tool"},
    {"id": "s", "type": "security", "tool": "gitleaks", "max_findings": -1},
    {"id": "s", "type": "security", "tool": "gitleaks", "target": "../escape"},
    {"id": "s", "type": "security", "tool": "osv-scanner", "offline": "yes"},
    {"id": "s", "type": "security", "tool": "semgrep", "config": "../rules.yml"},
])
def test_reject_invalid_security_check_config(tmp_path, bad_spec):
    spec = tmp_path / "olyder.json"
    spec.write_text(json.dumps({"goal": "sec", "checks": [bad_spec]}))
    with pytest.raises(ConfigError):
        load_spec(spec)


def test_security_check_permissions_and_missing_tool_block(tmp_path):
    no_exec = run_checks([{"id": "s1", "type": "security", "tool": "gitleaks"}], tmp_path, allow_exec=False)
    assert no_exec[0].status == "blocked"

    osv_net = run_checks([{"id": "s2", "type": "security", "tool": "osv-scanner"}], tmp_path, allow_exec=True, allow_network=False)
    assert osv_net[0].status == "blocked"

    semgrep_net = run_checks([{"id": "s3", "type": "security", "tool": "semgrep"}], tmp_path, allow_exec=True, allow_network=False)
    assert semgrep_net[0].status == "blocked"

    missing = run_checks(
        [{"id": "s4", "type": "security", "tool": "gitleaks", "executable": "nonexistent-olyder-scanner-xyz"}],
        tmp_path, allow_exec=True,
    )
    assert missing[0].status == "blocked"
    assert "unavailable" in missing[0].details.lower()


def test_security_gitleaks_clean_vuln_malformed_and_redaction(tmp_path):
    tools = tmp_path / "tools"
    tools.mkdir()
    clean_exe = _make_fake_scanner(tools, "gl_clean", "print('[]')\n")
    vuln_exe = _make_fake_scanner(
        tools, "gl_vuln",
        "import json; print(json.dumps([{'RuleID':'aws-key','File':'app.py','StartLine':3,'Description':'AWS key','Secret':'AKIAFAKE123456','Match':'token=AKIAFAKE123456'}]))\n",
    )
    bad_exe = _make_fake_scanner(tools, "gl_bad", "print('not json')\n")
    crash_exe = _make_fake_scanner(tools, "gl_crash", "import sys; sys.exit(2)\n")

    assert run_checks([{"id": "g1", "type": "security", "tool": "gitleaks", "executable": clean_exe}], tmp_path, allow_exec=True)[0].status == "pass"

    fail_res = run_checks([{"id": "g2", "type": "security", "tool": "gitleaks", "executable": vuln_exe}], tmp_path, allow_exec=True)[0]
    assert fail_res.status == "fail"
    parsed = json.loads(fail_res.details)
    assert parsed["finding_count"] == 1
    assert parsed["findings"][0]["rule_id"] == "aws-key"
    assert "AKIAFAKE123456" not in fail_res.details

    assert run_checks([{"id": "g3", "type": "security", "tool": "gitleaks", "executable": bad_exe}], tmp_path, allow_exec=True)[0].status == "blocked"
    assert run_checks([{"id": "g4", "type": "security", "tool": "gitleaks", "executable": crash_exe}], tmp_path, allow_exec=True)[0].status == "blocked"


def test_security_osv_and_semgrep_and_local_config_protection(tmp_path):
    tools = tmp_path / "tools"
    tools.mkdir()
    osv_exe = _make_fake_scanner(
        tools, "osv_vuln",
        "import json, sys; print(json.dumps({'results':[{'source':{'path':'requirements.txt'},'packages':[{'package':{'name':'demo','version':'1.0'},'vulnerabilities':[{'id':'GHSA-1234','summary':'Test vuln'}]}]}]})); sys.exit(1)\n",
    )
    sg_exe = _make_fake_scanner(
        tools, "sg_vuln",
        "import json, sys; print(json.dumps({'results':[{'check_id':'py.eval','path':'app.py','start':{'line':2},'extra':{'severity':'ERROR','message':'Avoid eval'}}]})); sys.exit(1)\n",
    )
    osv_res = run_checks(
        [{"id": "o1", "type": "security", "tool": "osv-scanner", "offline": True, "executable": osv_exe}],
        tmp_path, allow_exec=True, allow_network=False,
    )[0]
    assert osv_res.status == "fail"
    assert json.loads(osv_res.details)["findings"][0]["rule_id"] == "GHSA-1234"

    project = tmp_path / "project"
    project.mkdir()
    (project / "rules.yml").write_text("rules: []\n")
    (project / "app.py").write_text("x = 1\n")
    spec_path = project / "olyder.json"
    spec_path.write_text(json.dumps({
        "goal": "Semgrep local rule check",
        "checks": [{"id": "sg", "type": "security", "tool": "semgrep", "config": "rules.yml", "executable": sg_exe}],
    }))
    spec = load_spec(spec_path)
    ws = ProtectedWorkspace(spec, tmp_path / "state")
    assert not (ws.builder / "rules.yml").exists()
    sg_res = verify_once(spec, allow_exec=True, allow_network=False)
    assert sg_res["status"] == "failed"
    assert json.loads(sg_res["checks"][0]["details"])["findings"][0]["rule_id"] == "py.eval"
