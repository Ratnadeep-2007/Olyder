"""Portable verification fixtures run by the existing three-OS CI matrix."""
import json
import os
import shutil
import stat
import subprocess
import sys

import pytest

from olyder.cli import main
from olyder.sdk import Permissions, run


def spec_for(root, check):
    path = root / "olyder.json"
    path.write_text(json.dumps({"goal": "Verify a portable workspace", "checks": [check]}), encoding="utf-8")
    return path


@pytest.mark.parametrize("ending", [b"\n", b"\r\n"])
def test_paths_with_spaces_and_portable_line_endings(tmp_path, ending):
    project = tmp_path / "project with spaces"
    tests = project / "tests"
    tests.mkdir(parents=True)
    (project / "input file.txt").write_bytes(b"example" + ending)
    script = tests / "portable check.py"
    script.write_bytes(b"from pathlib import Path" + ending +
                       b"assert Path('input file.txt').read_text() == 'example\\n'" + ending)
    result = run(spec_for(project, {"id": "script", "type": "command",
                                   "argv": [sys.executable, "tests/portable check.py"]}),
                 permissions=Permissions(allow_exec=True))
    assert result["status"] == "passed", result
    assert result["checks"][0]["exit_code"] == 0
    assert (project / "input file.txt").read_bytes() == b"example" + ending


@pytest.mark.skipif(os.name == "nt", reason="Windows does not expose POSIX executable mode bits")
def test_posix_file_mode_survives_detached_verification(tmp_path):
    executable = tmp_path / "launch"
    executable.write_text("fixture\n", encoding="utf-8")
    executable.chmod(stat.S_IRUSR | stat.S_IWUSR | stat.S_IXUSR)
    code = "from pathlib import Path; from stat import S_IMODE; assert S_IMODE(Path('launch').stat().st_mode) == 0o700"
    result = run(spec_for(tmp_path, {"id": "mode", "type": "command", "argv": [sys.executable, "-c", code]}),
                 permissions=Permissions(allow_exec=True))
    assert result["status"] == "passed", result


def test_long_workspace_paths(tmp_path):
    name = "/".join(["nested-" + "x" * 65] * 4 + ["evidence.txt"])
    asset = tmp_path / name
    parent = tmp_path
    for directory in name.split("/")[:-1]:
        parent = parent / directory
        try:
            parent.mkdir()
        except OSError as error:
            winerror = getattr(error, "winerror", None)
            if winerror in (3, 206) and len(str(parent)) >= 248 and parent.parent.is_dir():
                pytest.skip(f"Windows rejected a {len(str(parent))}-character path (WinError {winerror})")
            raise
    asset.write_text("found\n", encoding="utf-8")
    assert len(str(asset)) > 260
    result = run(spec_for(tmp_path, {"id": "long-path", "type": "file", "path": name, "contains": "found"}))
    assert result["status"] == "passed", result


@pytest.mark.skipif(os.name != "nt", reason="Directory junctions are a Windows capability")
def test_windows_junction_is_rejected(tmp_path, capsys):
    project, outside = tmp_path / "project", tmp_path / "outside"
    project.mkdir()
    outside.mkdir()
    powershell = shutil.which("powershell")
    if powershell is None:
        pytest.skip("PowerShell is unavailable for creating a Windows junction fixture")
    created = subprocess.run(
        [powershell, "-NoProfile", "-NonInteractive", "-Command",
         "$ErrorActionPreference = 'Stop'; New-Item -ItemType Junction -Path $env:OLYDER_TEST_LINK -Target $env:OLYDER_TEST_TARGET | Out-Null"],
        env={**os.environ, "OLYDER_TEST_LINK": str(project / ".agents"), "OLYDER_TEST_TARGET": str(outside)},
        capture_output=True, text=True, timeout=15, check=False,
    )
    assert created.returncode == 0, created.stderr

    assert main(["setup", "codex", "--project", str(project), "--force"]) == 2
    assert "unsafe path" in capsys.readouterr().err
    assert not list(outside.iterdir())
