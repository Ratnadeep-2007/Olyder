"""Exercise defensive boundaries with synthetic inputs and no network."""
import json
import sys

import pytest

from olyder.cli import main
from olyder.config import ConfigError, load_spec
from olyder.sdk import Permissions, run


def write_spec(root, check):
    spec = root / "olyder.json"
    spec.write_text(json.dumps({"goal": "Verify a local check", "checks": [check]}), encoding="utf-8")
    return spec


def test_command_argv_metacharacters_are_literal(tmp_path):
    value = 'value & | < > "quoted"!'
    command = [sys.executable, "-c", "import sys; print(sys.argv[1])", value]
    result = run(write_spec(tmp_path, {"id": "literal", "type": "command",
                                      "argv": command, "contains": value}),
                 permissions=Permissions(allow_exec=True))
    assert result["status"] == "passed"
    assert result["checks"][0]["exit_code"] == 0


@pytest.mark.parametrize("payload", ["broken JSON", "[]", '{"goal": "Example", "checks": [123]}'])
def test_spec_rejects_non_contract_payloads(tmp_path, payload):
    spec = tmp_path / "olyder.json"
    spec.write_text(payload, encoding="utf-8")
    with pytest.raises(ConfigError):
        load_spec(spec)


def test_report_hides_quoted_credentials_and_private_key_blocks(tmp_path):
    samples = [
        'PASSWORD="synthetic multi word credential"',
        "passwd='synthetic second sample'",
        "-----BEGIN PRIVATE KEY-----\nSYNTHETIC-KEY-CONTENT\n-----END PRIVATE KEY-----",
    ]
    command = [sys.executable, "-c", "import sys; print(sys.argv[1]); print('check marker')",
               "\n".join(samples)]
    result = run(write_spec(tmp_path, {"id": "privacy", "type": "command", "argv": command}),
                 permissions=Permissions(allow_exec=True))
    assert result["status"] == "passed"
    for path in result["paths"].values():
        with open(path, encoding="utf-8") as source:
            report = source.read()
        assert "multi word credential" not in report
        assert "second sample" not in report
        assert "SYNTHETIC-KEY-CONTENT" not in report
        assert "check marker" in report
        assert "[REDACTED]" in report


def test_clipped_private_key_is_redacted_from_command_evidence(tmp_path):
    sample = ("-----BEGIN PRIVATE KEY-----\n" + "synthetic-only-key-material\n" * 200
              + "-----END PRIVATE KEY-----\ncheck completed")
    result = run(write_spec(tmp_path, {"id": "privacy", "type": "command",
                                      "argv": [sys.executable, "-c", "import sys; print(sys.argv[1])", sample]}),
                 permissions=Permissions(allow_exec=True))
    assert result["status"] == "passed"
    for path in result["paths"].values():
        with open(path, encoding="utf-8") as source:
            evidence = source.read()
        assert "synthetic-only-key-material" not in evidence
        assert "check completed" in evidence


def test_cli_diagnostics_redact_credential_values(tmp_path, capsys):
    spec = write_spec(tmp_path, {"id": "password='synthetic diagnostic credential'",
                                 "type": "invalid-check"})
    assert main(["plan", "--spec", str(spec)]) == 2
    error = capsys.readouterr().err
    assert "synthetic diagnostic credential" not in error
    assert "[REDACTED]" in error
