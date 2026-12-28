"""Model-free smoke tests through the public process and SDK entry points."""
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from olyder import __version__


REPO = Path(__file__).resolve().parents[1]


def cli(project, *args, stdin=None):
    # Use the same source as pytest when the CLI launches in a new directory.
    paths = [str(REPO / "src"), *filter(None, [os.environ.get("PYTHONPATH")])]
    return subprocess.run(
        [sys.executable, "-m", "olyder", *args],
        cwd=project, input=stdin, capture_output=True, encoding="utf-8",
        env={**os.environ, "PYTHONPATH": os.pathsep.join(paths), "PYTHONIOENCODING": "utf-8"},
        check=False, timeout=30,
    )


def file_spec(project):
    (project / "README.md").write_text("## Install\n", encoding="utf-8")
    spec = project / "olyder.json"
    spec.write_text(json.dumps({
        "goal": "Document installation",
        "checks": [{"id": "install", "type": "file", "path": "README.md", "contains": "## Install"}],
    }), encoding="utf-8")
    return spec


def summary(process, expected):
    assert process.returncode == expected, process.stderr or process.stdout
    return json.loads(process.stdout)


def test_version_and_help(tmp_path):
    version = cli(tmp_path, "--version")
    assert version.returncode == 0
    assert version.stdout.strip() == f"Olyder {__version__}"
    help_page = cli(tmp_path, "--help")
    assert help_page.returncode == 0
    assert "Independent verification" in help_page.stdout


def test_init_plan_and_verdicts(tmp_path):
    missing = cli(tmp_path, "verify")
    assert missing.returncode == 2
    assert "olyder init" in missing.stderr
    initialized = cli(tmp_path, "init")
    assert initialized.returncode == 0, initialized.stderr
    assert (tmp_path / "olyder.json").is_file()
    spec = file_spec(tmp_path)
    plan = summary(cli(tmp_path, "plan"), 0)
    assert [task["check_id"] for task in plan["tasks"]] == ["install"]
    assert summary(cli(tmp_path, "verify"), 0)["status"] == "passed"
    (tmp_path / "README.md").write_text("## Overview\n", encoding="utf-8")
    assert summary(cli(tmp_path, "verify"), 1)["status"] == "failed"

    data = json.loads(spec.read_text(encoding="utf-8"))
    data["checks"].append({"id": "command", "type": "command", "argv": ["python", "-V"]})
    spec.write_text(json.dumps(data), encoding="utf-8")
    (tmp_path / "README.md").write_text("## Install\n", encoding="utf-8")
    blocked = summary(cli(tmp_path, "verify"), 1)
    assert blocked["status"] == "blocked"
    report = json.loads((tmp_path / blocked["paths"]["json"]).read_text(encoding="utf-8"))
    assert report["checks"][1]["status"] == "blocked"
    assert report["checks"][1]["exit_code"] is None


def test_report_and_resume(tmp_path):
    file_spec(tmp_path)
    verified = summary(cli(tmp_path, "verify"), 0)
    run_id = verified["run_id"]
    report = summary(cli(tmp_path, "report", run_id), 0)
    resumed = summary(cli(tmp_path, "resume", run_id), 0)
    assert report["status"] == resumed["status"] == "passed"
    assert report["verified_revision"] == resumed["verified_revision"]
    assert resumed["resumed_verification_only"] and not resumed["replayed_builder"]


def test_doctor(tmp_path):
    diagnostics = summary(cli(tmp_path, "doctor"), 0)
    assert diagnostics["python"]
    assert diagnostics["protocol_support"]["mcp"]["transport"] == "stdio"


@pytest.mark.parametrize(("editor", "folder"), [
    ("claude", ".claude"), ("codex", ".agents"),
    ("antigravity", ".agents"), ("opencode", ".opencode"),
])
def test_editor_setup(tmp_path, editor, folder):
    installed = cli(tmp_path, "setup", editor)
    assert installed.returncode == 0, installed.stderr
    skill = tmp_path / folder / "skills/olyder/SKILL.md"
    # Setup intentionally writes LF even in a CRLF checkout.
    expected = (REPO / "skills/olyder/SKILL.md").read_text(encoding="utf-8")
    assert skill.read_bytes() == expected.encode("utf-8")


def test_demo(tmp_path):
    for flags, code, verdict in [((), 0, "passed"), (("--fail",), 1, "failed")]:
        demo = summary(cli(tmp_path, "demo", *flags), code)
        assert demo["status"] == verdict
        assert (tmp_path / demo["paths"]["html"]).is_file()


def test_mcp_stdio(tmp_path):
    file_spec(tmp_path)
    requests = [
        ("initialize", {"protocolVersion": "2025-03-26", "capabilities": {}}),
        ("tools/list", {}),
        ("tools/call", {"name": "olyder_plan", "arguments": {}}),
        ("tools/call", {"name": "olyder_verify", "arguments": {}}),
    ]
    frames = "".join(json.dumps({"jsonrpc": "2.0", "id": i, "method": method,
                                 "params": params}) + "\n"
                     for i, (method, params) in enumerate(requests))
    process = cli(tmp_path, "mcp", stdin=frames)
    assert process.returncode == 0, process.stderr
    initialize, tools, plan, verification = (json.loads(line)["result"] for line in process.stdout.splitlines())
    assert initialize["protocolVersion"] == "2025-03-26"
    assert {tool["name"] for tool in tools["tools"]} == {"olyder_plan", "olyder_verify"}
    assert not plan.get("isError") and not verification.get("isError")
    report = json.loads(verification["content"][0]["text"])
    assert report["status"] == "passed"


def test_sdk(tmp_path):
    from olyder.sdk import Permissions, run

    result = run(file_spec(tmp_path), permissions=Permissions())
    assert result["status"] == "passed"
    assert result["full_suite_executed"]
