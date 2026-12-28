import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

import pytest

from olyder.cli import main
from olyder.config import ConfigError, load_spec
from olyder.sdk import Permissions, run


def write_spec(root, **changes):
    path = root / "olyder.json"
    data = {"goal": "Review a local fixture", "checks": [
        {"id": "file", "type": "file", "path": "README.md"}
    ], **changes}
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


@pytest.mark.parametrize(("changes", "message"), [
    ({"checks": [{"type": "command", "id": "test", "argv": ["  "]}]}, "argv"),
    ({"checks": [{"type": "command", "id": "test", "argv": ["python", "\0"]}]}, "argv"),
    ({"checks": [{"type": "file", "id": "test", "path": "file\0"}]}, "file path"),
    ({"checks": [{"type": "http", "id": "test", "url": "http://example.invalid:invalid/"}]}, "URL"),
    ({"checks": [{"type": "browser", "id": "test", "url": "https://example.invalid",
                  "steps": [{"action": []}]}]}, "browser step"),
    ({"sources": ["https://[invalid"]}, "sources"),
    ({"builder": {"argv": ["python", "\0"]}}, "builder.argv"),
    ({"builder": {"model": {}}}, "builder.model"),
    ({"builder": {"model": "model\0name"}}, "builder.model"),
    ({"builder": {"model": "x" * 513}}, "builder.model"),
    ({"incremental": "true"}, "incremental"),
    ({"limits": {"max_iterations": 21}}, "max_iterations"),
])
def test_malformed_spec_fields_are_rejected(tmp_path, changes, message):
    with pytest.raises(ConfigError, match=message):
        load_spec(write_spec(tmp_path, **changes))


def test_duplicate_fields_are_refused(tmp_path):
    path = tmp_path / "olyder.json"
    path.write_text('{"goal":"First","goal":"Second","checks":[{"id":"file","type":"file","path":"a"}]}',
                    encoding="utf-8")
    with pytest.raises(ConfigError, match="Duplicate JSON field"):
        load_spec(path)


def test_approval_is_a_durable_receipt_and_has_no_execution_grant(tmp_path, capsys):
    marker = tmp_path / "executed"
    path = write_spec(tmp_path, checks=[{"id": "reviewed-command", "type": "command",
                                       "argv": [sys.executable, "-c", "open('executed','w').close()"]}])
    before = time.time()
    assert main(["approve", "--spec", str(path), "--by", "QA Operator"]) == 0
    receipt = json.loads(capsys.readouterr().out)
    assert receipt["phase"] == "contract_approved"
    assert receipt["actor"] == "QA Operator"
    assert before <= receipt["created_at"] <= time.time()
    assert receipt["spec_sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
    assert receipt["check_ids"] == ["reviewed-command"]
    assert main(["report", receipt["run_id"], "--workspace", str(tmp_path)]) == 0
    assert json.loads(capsys.readouterr().out) == receipt
    assert main(["resume", receipt["run_id"], "--workspace", str(tmp_path)]) == 1
    refusal = json.loads(capsys.readouterr().out)
    assert refusal["status"] == "blocked"
    assert refusal["stop_reason"] == "approval_receipt"
    assert "olyder report" in refusal["verifier_note"]
    assert run(path)["status"] == "blocked"
    assert not marker.exists()


def test_no_execution_or_external_write_without_grant(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    outside = tmp_path / "outside"
    path = write_spec(project, checks=[{"id": "exec", "type": "command",
                                       "argv": [sys.executable, "-c", "print('executed')"]}],
                      builder={"argv": [sys.executable, "-c",
                                        f"open({str(outside)!r}, 'w').close()"]})
    result = run(path)
    assert result["status"] == "blocked"
    assert result["checks"][0]["exit_code"] is None
    denied = run(path, permissions=Permissions(allow_exec=True, execute_builder=True))
    assert denied["status"] == "blocked"
    assert not outside.exists()


def test_no_network_without_grant(tmp_path, monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("Network transport was started")
    monkeypatch.setattr("olyder.checks.request.build_opener", unexpected)
    path = write_spec(tmp_path, checks=[{"id": "remote", "type": "http",
                                       "url": "https://example.invalid"}])
    report = run(path, permissions=Permissions(allow_exec=True))
    assert report["status"] == "blocked"
    assert "network" in report["checks"][0]["details"].lower()

def test_credential_scanner_omits_matching_bytes(tmp_path):
    marker = "ghp_" + "X" * 36
    path = tmp_path / "sample.json"
    path.write_text(marker, encoding="utf-8")
    script = Path(__file__).resolve().parents[1] / "scripts/scan_credentials.py"
    result = subprocess.run([sys.executable, str(script), str(path)],
                            capture_output=True, text=True, timeout=10, check=False)
    assert result.returncode == 1
    assert "github-token" in result.stdout
    assert marker not in result.stdout + result.stderr
