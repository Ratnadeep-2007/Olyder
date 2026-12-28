import errno
import json
from pathlib import Path
import sys
import time
from types import SimpleNamespace

from olyder.cli import main
from olyder.plugins import register_exporter
from olyder.sdk import Permissions, run
from olyder.state import RunStore


def spec_for(root, check=None):
    spec = root / "olyder.json"
    (root / "README.md").write_text("ok\n", encoding="utf-8")
    spec.write_text(json.dumps({"goal": "Verify saved evidence", "checks": [
        check or {"id": "readme", "type": "file", "path": "README.md"}
    ]}), encoding="utf-8")
    return spec


def test_corrupt_checkpoint_is_a_cli_error(tmp_path, capsys):
    spec = spec_for(tmp_path)
    first = run(spec)
    store = RunStore(tmp_path / ".olyder" / "runs")
    with store.connect() as connection:
        connection.execute("UPDATE runs SET data = ? WHERE id = ?", ("[]", first["run_id"]))
    assert main(["resume", first["run_id"], "--workspace", str(tmp_path)]) == 2
    assert "Corrupt run checkpoint" in capsys.readouterr().err


def test_disk_full_preserves_previous_complete_report(tmp_path, monkeypatch):
    spec = spec_for(tmp_path)
    first = run(spec)
    original = {path: Path(path).read_bytes() for path in first["paths"].values()}
    write_text = Path.write_text

    def full_disk(path, data, *args, **kwargs):
        if path.name == "report.html":
            raise OSError(errno.ENOSPC, "Simulated disk full")
        return write_text(path, data, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", full_disk)
    second = run(spec)
    assert second["status"] == "blocked"
    assert second["stop_reason"] == "artifact_generation_failed"
    assert second["paths"] == {}
    for path, evidence in original.items():
        assert Path(path).read_bytes() == evidence


def test_export_failure_does_not_publish_a_pass_report(tmp_path):
    def unavailable(_report):
        raise OSError(errno.ENOSPC, "Simulated exporter storage failure")

    register_exporter("test-failing-export", unavailable, trusted=True)
    result = run(spec_for(tmp_path), exporters=("test-failing-export",))
    assert result["status"] == "blocked"
    assert result["stop_reason"] == "artifact_generation_failed"
    assert not (tmp_path / ".olyder" / "report.json").exists()


def test_missing_executable_is_blocked(tmp_path):
    check = {"id": "missing", "type": "command", "argv": ["missing-olyder-fixture-executable"]}
    result = run(spec_for(tmp_path, check), permissions=Permissions(allow_exec=True))
    assert result["status"] == "blocked"
    [evidence] = result["checks"]
    assert evidence["exit_code"] is None
    assert "Executable unavailable" in evidence["details"]


def test_command_timeout_reports_failure(tmp_path):
    check = {"id": "timeout", "type": "command", "timeout": 1,
             "argv": [sys.executable, "-c", "import time; time.sleep(30)"]}
    result = run(spec_for(tmp_path, check), permissions=Permissions(allow_exec=True))
    assert result["status"] == "failed"
    assert "Timed out" in result["checks"][0]["details"]

def test_deadline_and_failed_rewrite_leave_no_pass_report(tmp_path, monkeypatch):
    expired = False
    write_text = Path.write_text
    clock = SimpleNamespace(monotonic=lambda: float("inf") if expired else time.monotonic())
    monkeypatch.setattr("olyder.sdk.time", clock)
    monkeypatch.setattr("olyder.report.time", clock, raising=False)

    def stall_at_html(path, data, *args, **kwargs):
        nonlocal expired
        if path.name == "report.html":
            if expired:
                raise OSError(errno.ENOSPC, "Blocked report could not be written")
            expired = True
        return write_text(path, data, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", stall_at_html)
    result = run(spec_for(tmp_path))
    assert result["status"] == "blocked"
    assert not (tmp_path / ".olyder" / "report.json").exists()


def test_failed_publication_restores_preceding_formats(tmp_path, monkeypatch):
    spec = spec_for(tmp_path)
    first = run(spec)
    previous = {path: Path(path).read_bytes() for path in first["paths"].values()}
    replace = Path.replace

    def fail_final_replace(source, destination):
        if Path(destination).name == "report.json":
            raise PermissionError("Simulated report.json sharing violation")
        return replace(source, destination)

    monkeypatch.setattr(Path, "replace", fail_final_replace)
    result = run(spec)
    assert result["status"] == "blocked"
    assert result["paths"] == {}
    for path, evidence in previous.items():
        assert Path(path).read_bytes() == evidence
