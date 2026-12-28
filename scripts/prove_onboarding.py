"""Time the documented first-use workflow from a clean wheel install."""
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import venv


REPO = Path(__file__).resolve().parents[1]


def main():
    environment = os.environ.copy()
    environment.pop("PYTHONPATH", None)
    measurements = {}

    def step(label, argv, *, cwd, expected=0):
        started = time.perf_counter()
        result = subprocess.run(argv, cwd=cwd, env=environment, capture_output=True,
                                text=True, encoding="utf-8", errors="replace", timeout=60)
        measurements[label] = {"seconds": round(time.perf_counter() - started, 3),
                               "exit": result.returncode}
        if result.returncode != expected:
            raise SystemExit(f"{label} returned {result.returncode}, expected {expected}\n"
                             f"{result.stdout[-2000:]}\n{result.stderr[-2000:]}")

    with TemporaryDirectory(prefix="olyder-onboarding-") as scratch:
        project = Path(scratch)
        wheels = project / "wheels"
        step("build", [sys.executable, "-m", "build", "--wheel", "--no-isolation", "--outdir", str(wheels)],
             cwd=REPO)
        environment_path = project / ".venv"
        started = time.perf_counter()
        venv.EnvBuilder(with_pip=True).create(environment_path)
        measurements["environment"] = {"seconds": round(time.perf_counter() - started, 3), "exit": 0}
        python = environment_path / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        step("install", [str(python), "-m", "pip", "install", "--no-index", "--no-deps",
                         str(next(wheels.glob("*.whl")))], cwd=project)
        module = [str(python), "-m", "olyder"]
        step("setup", [*module, "setup", "codex"], cwd=project)
        assert (project / ".agents/skills/olyder/SKILL.md").is_file()
        step("first_pass", [*module, "demo"], cwd=project)
        step("first_fail", [*module, "demo", "--fail"], cwd=project, expected=1)
        step("replay", [str(python), str(REPO / "examples/demo-app/replay_regression.py")], cwd=project)
        reports = project / ".olyder/pricing-proof"
        failed, passed = (json.loads((reports / case / "report.json").read_text(encoding="utf-8"))
                          for case in ("discount-regression", "discount-fixed"))
        assert (failed["status"], passed["status"]) == ("failed", "passed")
        assert failed["spec_sha256"] == passed["spec_sha256"]
        measurements["repair_verdicts"] = [failed["status"], passed["status"]]

    print(json.dumps(measurements))


if __name__ == "__main__":
    main()
