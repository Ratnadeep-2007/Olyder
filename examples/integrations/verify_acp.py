"""Act as a local fake editor and call the read-only Olyder ACP bridge."""
import asyncio
import json
from pathlib import Path
import sys

try:
    from acp import PROTOCOL_VERSION, spawn_agent_process, text_block
    from acp.interfaces import Client
except ImportError:
    raise SystemExit("Install the optional SDK with python -m pip install 'olyder[acp]'.")


class Editor(Client):
    def __init__(self):
        self.message = asyncio.Future()

    async def session_update(self, session_id, update, **kwargs):
        if not self.message.done():
            self.message.set_result(update.content.text)

    async def request_permission(self, session_id, tool_call, options, **kwargs):
        return {"outcome": {"outcome": "cancelled"}}


async def verify() -> int:
    workspace = Path(__file__).resolve().parent
    editor = Editor()
    async with spawn_agent_process(
        editor, sys.executable, "-m", "olyder", "acp", "--workspace", str(workspace),
        transport_kwargs={"stderr": asyncio.subprocess.DEVNULL},
    ) as (connection, _):
        initialized = await connection.initialize(protocol_version=PROTOCOL_VERSION)
        if initialized.protocol_version != PROTOCOL_VERSION:
            return 2
        session = await connection.new_session(cwd=str(workspace), mcp_servers=[])
        result = await connection.prompt(session_id=session.session_id, prompt=[text_block("verify")])
        if result.stop_reason != "end_turn":
            return 2
        report = json.loads(await editor.message)
        print(json.dumps(report))
        return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    try:
        raise SystemExit(asyncio.run(asyncio.wait_for(verify(), timeout=20)))
    except (OSError, TimeoutError, ValueError, KeyError):
        print("Could not complete the ACP verification exchange.", file=sys.stderr)
        raise SystemExit(2)
