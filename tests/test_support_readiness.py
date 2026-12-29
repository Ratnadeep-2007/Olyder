import json
import sys

from olyder.cli import main


def test_cli_events_are_correlated_and_do_not_echo_output(tmp_path, capsys):
    spec = tmp_path / "olyder.json"
    fixture = "synthetic command output"
    spec.write_text(json.dumps({"goal": "Verify the event trace", "checks": [{
        "id": "exit", "type": "command",
        "argv": [sys.executable, "-c", f"print({fixture!r})"],
    }]}), encoding="utf-8")
    assert main(["verify", "--spec", str(spec), "--allow-exec", "--events",
                 "--output", str(tmp_path / "reports")]) == 0
    output = capsys.readouterr()
    summary = json.loads(output.out)
    events = [json.loads(line) for line in output.err.splitlines()]
    assert [event["type"] for event in events] == [
        "run_started", "process_started", "process_completed", "run_finished",
    ]
    assert {event["run_id"] for event in events} == {summary["run_id"]}
    assert events[-2]["returncode"] == 0
    assert events[-1]["status"] == "passed"
    assert fixture not in output.err


def test_doctor_guides_missing_setup(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr("olyder.diagnostics.shutil.which", lambda _: None)
    assert main(["doctor", "--workspace", str(tmp_path)]) == 0
    diagnostics = json.loads(capsys.readouterr().out)
    guidance = {item["id"]: item["action"] for item in diagnostics["fixes"]}
    assert "olyder init" in guidance["missing-spec"]
    assert "Docker" in guidance["docker-cli"]
    assert "Git" in guidance["git"]


def test_doctor_guides_invalid_spec(tmp_path, capsys):
    (tmp_path / "olyder.json").write_text("not json", encoding="utf-8")
    assert main(["doctor", "--workspace", str(tmp_path)]) == 0
    diagnostics = json.loads(capsys.readouterr().out)
    assert any(item["id"] == "invalid-spec" and "olyder plan" in item["action"]
               for item in diagnostics["fixes"])
