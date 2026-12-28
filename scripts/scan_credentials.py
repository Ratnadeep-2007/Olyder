"""Bounded credential signature scan. Reports only matching file paths and rule names."""
import argparse
from pathlib import Path
import re
import subprocess
import sys


RULES = {
    "github-token": re.compile(rb"(?<![A-Za-z0-9_])(?:gh[pousr]_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{80,90})(?![A-Za-z0-9_])"),
    "aws-key-id": re.compile(rb"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"),
    "private-key-block": re.compile(rb"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----\s+[A-Za-z0-9+/]{48,}"),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tracked", action="store_true")
    parser.add_argument("paths", nargs="*", type=Path)
    args = parser.parse_args()
    if not args.tracked and not args.paths:
        parser.error("select --tracked or supply files")
    paths = args.paths
    if args.tracked:
        files = subprocess.check_output(["git", "ls-files", "-z"], timeout=15)
        paths.extend(Path(item.decode("utf-8", "surrogateescape")) for item in files.split(b"\0") if item)
    matches = 0
    scanned = 0
    omitted = 0
    for path in dict.fromkeys(paths):
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 16_000_000:
            omitted += 1
            continue
        payload = path.read_bytes()
        scanned += 1
        for name, rule in RULES.items():
            if rule.search(payload):
                matches += 1
                print(f"{name} in {str(path)!r}")
    print(f"Scanned {scanned} files, omitted {omitted}, found {matches} file/rule matches")
    return 1 if matches else 2 if omitted else 0


if __name__ == "__main__":
    sys.exit(main())
