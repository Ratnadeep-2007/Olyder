"""Run the detached verifier on a reproducible offline scale fixture."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import tracemalloc

from olyder.sdk import run

FILES = 2500
CHECKS = 40
MAX_SECONDS = 60
MAX_HEAP_MIB = 64


def main() -> int:
    with TemporaryDirectory(prefix="olyder-scale-") as temporary:
        project = Path(temporary)
        data = project / "fixture"
        data.mkdir()
        for index in range(FILES):
            (data / f"{index:04d}.txt").write_text(f"fixture-{index}\n", encoding="utf-8")
        with (project / "large.bin").open("wb") as output:
            for _ in range(18):
                output.write(b"z" * (1024 * 1024))
        spec = project / "olyder.json"
        spec.write_text(json.dumps({
            "goal": "Validate the scale fixture using locked file checks.",
            "limits": {"max_seconds": MAX_SECONDS},
            "checks": [{"id": f"item-{index}", "type": "file",
                        "path": f"fixture/{index:04d}.txt", "contains": f"fixture-{index}\n"}
                       for index in range(CHECKS)],
        }), encoding="utf-8")

        tracemalloc.start()
        started = time.monotonic()
        try:
            result = run(spec)
            _, peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        duration = time.monotonic() - started
    heap = peak / (1024 * 1024)
    print(json.dumps({"files": FILES + 1, "checks": CHECKS, "verdict": result["status"],
                      "wall_seconds": round(duration, 3), "python_heap_mib": round(heap, 3)}))
    return 0 if (result["status"] == "passed" and result["full_suite_executed"]
                 and duration < MAX_SECONDS and heap < MAX_HEAP_MIB) else 1


if __name__ == "__main__":
    raise SystemExit(main())
