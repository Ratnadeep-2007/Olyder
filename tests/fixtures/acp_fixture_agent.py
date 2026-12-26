"""Disposable ACP v1 fixture. Writes only into the cwd given by the client.

Not a production coding agent or a paid-model test.
"""
import asyncio
import sys
from pathlib import Path

from acp import Agent, InitializeResponse, NewSessionResponse, PromptResponse, PROTOCOL_VERSION, RequestError, run_agent


class FixtureAgent(Agent):
    def __init__(self):
        self.cwd = None

    def on_connect(self, conn):
        self.conn = conn

    async def initialize(self, protocol_version, **kwargs):
        return InitializeResponse(protocol_version=PROTOCOL_VERSION)

    async def new_session(self, cwd, **kwargs):
        if "--expect-workspace" in sys.argv:
            expected = Path(sys.argv[sys.argv.index("--expect-workspace") + 1])
            if expected != Path(cwd):
                raise ValueError("ACP fixture got a different workspace")
        self.cwd = Path(cwd)
        return NewSessionResponse(session_id="olyder-acp-fixture")

    async def prompt(self, session_id, prompt, **kwargs):
        if session_id != "olyder-acp-fixture" or self.cwd is None:
            raise ValueError("Unexpected ACP session")
        if "--noisy-stderr" in sys.argv:
            print("fixture-private-stderr" * 32768, file=sys.stderr, flush=True)
            for _ in range(12):
                try:
                    await self.conn.read_text_file(path="answer.py", session_id=session_id)
                except RequestError as exc:
                    if exc.code != -32601:
                        raise
                else:
                    raise ValueError("Client unexpectedly granted a filesystem request")
        if "--refuse" in sys.argv:
            return PromptResponse(stop_reason="refusal")
        answer = 7 if "--wrong-answer" in sys.argv else 42
        (self.cwd / "answer.py").write_text(f"answer = {answer}\n", encoding="utf-8")
        return PromptResponse(stop_reason="end_turn")


async def main():
    await run_agent(FixtureAgent())


if __name__ == "__main__":
    asyncio.run(main())
