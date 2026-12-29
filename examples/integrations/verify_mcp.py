"""Call the local Olyder MCP server over its newline-delimited stdio transport."""
import json
from pathlib import Path
import subprocess
import sys


def main() -> int:
    messages = [
        {"id": 1, "method": "initialize", "params": {
            "protocolVersion": "2025-03-26", "capabilities": {},
            "clientInfo": {"name": "olyder-example", "version": "1"},
        }},
        {"method": "notifications/initialized"},
        {"id": 2, "method": "tools/call", "params": {"name": "olyder_verify", "arguments": {}}},
    ]
    frames = "".join(json.dumps({"jsonrpc": "2.0", **message}) + "\n" for message in messages)
    workspace = Path(__file__).resolve().parent
    try:
        process = subprocess.run(
            [sys.executable, "-m", "olyder", "mcp", "--workspace", str(workspace)],
            input=frames, encoding="utf-8", capture_output=True, timeout=20, check=False,
        )
        if process.returncode != 0:
            print("MCP process failed. Check the installed Olyder environment.", file=sys.stderr)
            return 2
        replies = {reply["id"]: reply["result"]
                   for line in process.stdout.splitlines() if (reply := json.loads(line)).get("id")}
        if replies[1]["protocolVersion"] != "2025-03-26" or replies[2].get("isError"):
            raise ValueError("Unusable MCP response")
        report = json.loads(replies[2]["content"][0]["text"])
    except (OSError, subprocess.TimeoutExpired, KeyError, ValueError, IndexError):
        print("Could not complete the MCP verification exchange.", file=sys.stderr)
        return 2
    print(json.dumps(report))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
