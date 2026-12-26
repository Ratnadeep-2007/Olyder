import json
import sys
from pathlib import Path

import pytest

from olyder.execution import ExitStatus
from olyder.sdk import Permissions, run


def test_report_keeps_raw_exit_code_after_command_timeout(tmp_path):
    spec = tmp_path / "olyder.json"
    spec.write_text(json.dumps({"goal": "Bound the command runtime", "checks": [{
        "id": "slow", "type": "command", "timeout": 1,
        "argv": [sys.executable, "-c", "import time; time.sleep(30)"],
    }]}), encoding="utf-8")

    result = run(spec, permissions=Permissions(allow_exec=True))
    report = json.loads(Path(result["paths"]["json"]).read_text(encoding="utf-8"))

    assert report["status"] == "failed"
    [check] = report["checks"]
    assert check["status"] == "fail"
    assert "Timed out" in check["details"]
    assert type(check["exit_code"]) is int


@pytest.mark.parametrize("docker_exit", [125, 126, 127])
def test_docker_launch_failure_remains_blocked_and_records_cli_exit(tmp_path, monkeypatch, docker_exit):
    def fake_docker_run(argv, *, cwd, stdout, timeout):
        assert argv[:2] == ["docker", "run"]
        return ExitStatus(docker_exit, False, 0)

    monkeypatch.setattr("olyder.execution.shutil.which", lambda name: name)
    monkeypatch.setattr("olyder.checks.managed_run", fake_docker_run)
    spec = tmp_path / "olyder.json"
    spec.write_text(json.dumps({"goal": "Verify a container command exit", "checks": [{
        "id": "command", "type": "command", "exit_code": docker_exit,
        "argv": ["python", "-c", "raise SystemExit(0)"],
    }]}), encoding="utf-8")

    result = run(spec, permissions=Permissions(allow_exec=True), backend="docker")
    report = json.loads(Path(result["paths"]["json"]).read_text(encoding="utf-8"))

    assert report["status"] == "blocked"
    assert report["full_suite_executed"] is False
    [check] = report["checks"]
    assert check["status"] == "blocked"
    assert check["exit_code"] == docker_exit
