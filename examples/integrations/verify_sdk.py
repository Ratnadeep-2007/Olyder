"""Run the sample's file-only checks from an application."""
import json
from pathlib import Path

from olyder.sdk import Permissions, run


def main() -> int:
    result = run(Path(__file__).with_name("olyder.json"), permissions=Permissions())
    print(json.dumps({"status": result["status"], "run_id": result["run_id"], "paths": result["paths"]}))
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
