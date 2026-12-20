"""Replay the offline Proof Sprint with the current Olyder CLI."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from uuid import uuid4


def verify(project: Path, output: Path, expected_exit: int) -> dict:
    env = os.environ.copy()
    env["PATH"] = os.pathsep.join([str(Path(sys.executable).parent), env.get("PATH", os.defpath)])
    completed = subprocess.run(
        [sys.executable, "-m", "olyder", "verify", "--allow-exec", "--output", str(output)],
        cwd=project,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=100,
    )
    if completed.returncode != expected_exit:
        raise SystemExit(f"Unexpected verifier exit {completed.returncode}:\n{completed.stdout}{completed.stderr}")

    result = json.loads(completed.stdout)
    if result["artifact_status"] != "complete" or result["budget"]["calls"] != 0:
        raise SystemExit(f"Incomplete or non-offline evidence for {output.name}")

    report = json.loads((output / "report.json").read_text(encoding="utf-8"))
    if not report["full_suite_executed"]:
        raise SystemExit(f"Only partial scenario coverage for {output.name}")
    print(f"{report['status']}: {report['run_id']} ({output / 'report.json'})")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="New directory for the two verification reports")
    requested_output = parser.parse_args().output
    output = (requested_output or Path(".olyder/proof-sprint/replays", uuid4().hex)).resolve()
    fixture = Path(__file__).resolve().parent
    approved = (fixture / "checkout_agent.py").read_bytes()
    coupon_rule = b'"QUARTER_OFF": 25'
    if approved.count(coupon_rule) != 1:
        raise SystemExit("The reviewed coupon rule has changed.")
    try:
        output.mkdir(parents=True)
    except FileExistsError:
        raise SystemExit(f"Choose a new output directory to preserve existing evidence: {output}") from None

    with tempfile.TemporaryDirectory(prefix="olyder-proof-sprint-") as directory:
        project = Path(directory)
        for name in ("olyder.json", "test_checkout_agent.py"):
            shutil.copyfile(fixture / name, project / name)
        shutil.copyfile(fixture.parent / "demo-app" / "pricing.py", project / "pricing.py")
        candidate = project / "checkout_agent.py"
        candidate.write_bytes(approved.replace(coupon_rule, b'"QUARTER_OFF": 0', 1))
        baseline = verify(project, output / "baseline", expected_exit=1)
        candidate.write_bytes(approved)
        retest = verify(project, output / "retest", expected_exit=0)

    if (baseline["status"], retest["status"]) != ("failed", "passed"):
        raise SystemExit("Expected a failed baseline and a passing retest.")
    if any(baseline[key] != retest[key] for key in ("spec_sha256", "checker_sha256")):
        raise SystemExit("The acceptance contract or checker changed during the replay.")
    baseline_checks = {check["id"]: check["status"] for check in baseline["checks"]}
    retest_checks = {check["id"]: check["status"] for check in retest["checks"]}
    if retest_checks.get("coupon-quote") != "pass" or baseline_checks != (
        retest_checks | {"coupon-quote": "fail"}
    ):
        raise SystemExit("The coupon check must be the only check that changes.")


if __name__ == "__main__":
    main()
