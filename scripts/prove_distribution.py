"""Build two candidate archives and smoke the installed wheel offline."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import venv

from verify_distribution import verify


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source_payload(archive):
    with tarfile.open(archive, "r:gz") as members:
        return {member.name: hashlib.sha256(members.extractfile(member).read()).hexdigest()
                for member in members if member.isfile()}


def build(output, environment):
    subprocess.run([sys.executable, "-m", "build", "--no-isolation", "--outdir", str(output)],
                   env=environment, check=True, timeout=65)
    verify(output)
    return next(output.glob("*.whl")), next(output.glob("*.tar.gz"))


def main():
    environment = dict(os.environ)
    environment.pop("PYTHONPATH", None)
    environment["SOURCE_DATE_EPOCH"] = "1735689600"
    repo = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory(prefix="olyder-build-proof-") as directory:
        root = Path(directory)
        first, first_source = build(root / "first", environment)
        second, second_source = build(root / "second", environment)
        wheel_digest = digest(first)
        assert wheel_digest == digest(second), "Repeated wheel hashes differ"
        assert source_payload(first_source) == source_payload(second_source), "Source archive contents differ"
        identical_sdist = digest(first_source) == digest(second_source)
        installation = root / "wheel-test"
        venv.EnvBuilder(with_pip=True).create(installation)
        interpreter = installation / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        subprocess.run([str(interpreter), "-m", "pip", "install", "--no-index", "--no-deps", str(first)],
                       cwd=root, env=environment, check=True, timeout=30)
        subprocess.run([str(interpreter), str(repo / "scripts/smoke_installed.py")],
                       cwd=root, env=environment, check=True, timeout=45)
        print(json.dumps({"wheel_sha256": wheel_digest, "sdist_payloads_identical": True,
                          "sdist_archive_bytes_identical": identical_sdist, "fresh_wheel_smoke": "passed"}))


if __name__ == "__main__":
    main()
