"""Offline validation of Olyder PyPI source and wheel archives.

Never extracts archives or executes embedded files. Intended for CI gates
before any release is authorized.
"""
from __future__ import annotations

import configparser
import email
import os
from pathlib import Path, PurePosixPath
import tarfile
import tomllib
import zipfile


def _assert_no_sensitive_entries(names: set[str]) -> None:
    forbidden = {".env", "id_rsa", "id_ed25519", ".ssh", ".netrc", ".npmrc", ".pypirc", "tests"}
    for entry in names:
        path = PurePosixPath(entry)
        if (path.is_absolute() or ".." in path.parts or chr(92) in entry or ":" in entry
                or any(part.casefold() in forbidden or part.casefold().startswith((".git", ".env."))
                       for part in path.parts)
                or path.suffix.lower() in {".pem", ".p12", ".pfx", ".key"}):
            raise AssertionError(f"Unexpected sensitive/private artifact: {entry}")


def verify(folder: Path = Path("dist")) -> None:
    project = tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))["project"]
    name, version = project["name"], project["version"]
    assert name == "Olyder", f"Unexpected distribution name: {name}"
    tag = os.environ.get("RELEASE_TAG")
    if tag:
        assert tag == f"v{version}", f"Release tag {tag!r} does not match package version {version!r}"

    wheel = list(folder.glob("olyder-*.whl"))
    sdist = list(folder.glob("olyder-*.tar.gz"))
    assert len(wheel) == len(sdist) == 1, "Expected exactly one wheel and one source archive"
    assert wheel[0].name == f"olyder-{version}-py3-none-any.whl", wheel[0]
    assert sdist[0].name == f"olyder-{version}.tar.gz", sdist[0]

    canonical_skill = Path("skills/olyder/SKILL.md").read_bytes()
    with zipfile.ZipFile(wheel[0]) as z:
        entries = set(z.namelist())
        _assert_no_sensitive_entries(entries)
        skill = "olyder/data/SKILL.md"
        assert skill in entries, "Packaged wheel is missing the Olyder skill"
        assert z.read(skill) == canonical_skill, "Wheel skill bytes differ from the canonical source"
        assert "name: olyder" in z.read(skill).decode("utf-8")
        assert "description:" in z.read(skill).decode("utf-8").split("---", 2)[1]
        assert "olyder/__main__.py" in entries
        assert "olyder/skill_install.py" in entries

        meta = f"olyder-{version}.dist-info/METADATA"
        assert meta in entries, "Missing wheel metadata"
        parsed = email.message_from_bytes(z.read(meta))
        assert parsed.get("Name") == name
        assert parsed.get("Version") == version
        assert parsed.get("Requires-Python") == ">=3.11"
        assert all("extra ==" in item for item in parsed.get_all("Requires-Dist", [])), (
            "Core installation unexpectedly requires a runtime dependency"
        )
        assert parsed.get("License-Expression") == "Apache-2.0"
        assert parsed.get("License-File") == "LICENSE"
        assert f"olyder-{version}.dist-info/licenses/LICENSE" in entries
        entry_file = f"olyder-{version}.dist-info/entry_points.txt"
        assert entry_file in entries, "Missing console entry point"
        parser = configparser.ConfigParser()
        parser.read_string(z.read(entry_file).decode("utf-8"))
        assert parser["console_scripts"]["olyder"] == "olyder.cli:main"

    with tarfile.open(sdist[0], "r:gz") as tar:
        entries = set(tar.getnames())
        _assert_no_sensitive_entries(entries)
        prefix = f"olyder-{version}/"
        assert all(x == f"olyder-{version}" or x.startswith(prefix) for x in entries), "Unexpected source archive layout"
        for file in ("README.md", "LICENSE", "pyproject.toml", "src/olyder/data/SKILL.md"):
            assert prefix + file in entries, f"Missing source artifact: {file}"
        for skill in ("src/olyder/data/SKILL.md", "skills/olyder/SKILL.md"):
            skill_entry = tar.extractfile(prefix + skill)
            assert skill_entry is not None and skill_entry.read() == canonical_skill, skill
        meta_entry = tar.extractfile(prefix + "PKG-INFO")
        assert meta_entry is not None
        parsed = email.message_from_bytes(meta_entry.read())
        assert parsed.get("Name") == name
        assert parsed.get("Version") == version
        assert parsed.get("License-Expression") == "Apache-2.0"
        assert parsed.get("License-File") == "LICENSE"
    print(f"Verified distribution archives: {name} {version}, license, console CLI and embedded skill")


if __name__ == "__main__":
    verify()
