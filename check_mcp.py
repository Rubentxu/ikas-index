"""Prueba de interoperabilidad. Requiere pip install 'mcp>=1.20,<2'."""

import asyncio
import os
import sys
import tempfile

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from ikas_index import Index


async def main():
    with tempfile.TemporaryDirectory() as home:
        x = Index(home)
        x.load("examples/demo.srt")
        x.db.close()
        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "ikas_index", "mcp"],
            env=dict(
                IK_HOME=home,
                PATH=os.getenv("PATH", ""),
                IK_MCP_COMPACT=os.getenv("IK_MCP_COMPACT", "0"),
            ),
        )
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                names = {t.name for t in (await session.list_tools()).tools}
                assert "discover" in names and not names & {
                    "sync_notes",
                    "control",
                    "load",
                    "resolve",
                    "work",
                    "propose",
                    "ingest",
                }
                info = (await session.call_tool("discover", {})).structuredContent[
                    "data"
                ]
                r = await session.call_tool("execute", {"steps": info["example"]})
                assert (
                    not r.isError
                    and r.structuredContent["data"]["result"][0]["start"] == 8
                )
                print(len(names), "herramientas de lectura, receta OK")


if __name__ == "__main__":
    asyncio.run(main())
