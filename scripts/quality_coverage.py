"""Run the full Python suite under coverage and gate acceptance-critical policy."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


def main():
    with TemporaryDirectory(prefix="olyder-coverage-") as scratch:
        data = f"--data-file={Path(scratch) / '.coverage'}"
        prefix = [sys.executable, "-m", "coverage"]
        subprocess.run([*prefix, "run", data, "--branch", "--source=olyder", "-m", "pytest",
                        "-q", "-p", "no:cacheprovider"], check=True)
        subprocess.run([*prefix, "report", data], check=True)
        subprocess.run([*prefix, "report", data, "--include=*/contracts.py,*/privacy.py",
                        "--show-missing", "--fail-under=95"], check=True)


if __name__ == "__main__":
    main()
