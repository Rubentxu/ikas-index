"""Run from the root of ikas-index: python3 pilots/mcp_agent.py [/tmp/trans.txt]"""

import asyncio
import json
import os
import subprocess
import sys
import tempfile
from contextlib import asynccontextmanager
from importlib.metadata import version
from pathlib import Path

from mcp import ClientSession, McpError, StdioServerParameters
from mcp.client.stdio import stdio_client

stats = {"client": version("mcp"), "profiles": {}, "checks": {}, "diagnostics": {}}
checks = stats["checks"]
diag = stats["diagnostics"]


@asynccontextmanager
async def connect(home, compact=True, curate=False):
    key = f"{'compact' if compact else 'full'}-{'curate' if curate else 'read'}"
    env = dict(
        PATH=os.environ["PATH"],
        IK_HOME=home,
        IK_GLOSSARY=str(Path("examples/gamedev.json").resolve()),
        IK_MCP_COMPACT=str(int(compact)),
        IK_MCP_CURATE=str(int(curate)),
    )
    params = StdioServerParameters(
        command=sys.executable, args=["-m", "ikas_index", "mcp"], env=env
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            init = await session.initialize()
            tools = (await session.list_tools()).tools
            names = {t.name for t in tools}

            async def tool(opname, **args):
                try:
                    r = await session.call_tool(opname, args)
                except McpError as exc:
                    return {"error": str(exc)}
                if r.isError:
                    return {"error": r.content[0].text}
                return r.structuredContent["data"]

            d = await tool("discover")
            stats["profiles"][key] = dict(
                version=init.serverInfo.version,
                protocol=init.protocolVersion,
                listed=len(names),
                known=len(d["operations"]),
                unlisted_changes=sorted(
                    (set(d["operations"]) - names)
                    & {"watch", "grade", "review", "card"}
                ),
            )
            checks[key + "_private_absent"] = not names & {
                "sync_notes",
                "work",
                "resolve",
                "ingest",
                "load",
            }
            yield tool


def denied(r):
    return isinstance(r, dict) and "error" in r


async def run(home, txt=None):
    prep = [["examples/demo.srt"]]
    if txt:
        prep.append([txt, "--url", "https://www.youtube.com/watch?v=YKhldkWFodg"])
    for args in prep:
        subprocess.run(
            [sys.executable, "-m", "ikas_index", "load", *args],
            check=True,
            capture_output=True,
            env={"PATH": os.environ["PATH"], "IK_HOME": home},
        )
    async with connect(home) as t:
        hits = await t("search", question="MCP y skills", k=1)
        checks["demo_72s"] = hits[0]["start"] == 72.5
        a = dict(id=hits[0]["id"], n=hits[0]["n"])
        checks["propose_denied"] = denied(await t("propose", **a))
        checks["negative_control"] = not (await t("search", question="Kubernetes"))
        checks["invalid_type_k"] = denied(await t("search", question="MCP", k=True))
        checks["invalid_limit"] = denied(await t("search", question="MCP", k=31))
        recipe = (await t("discover"))["example"]
        checks["chain_context"] = len((await t("execute", steps=recipe))["result"]) >= 2
        recipe[0]["args"]["question"] = "zzyyxxmissing"
        diag["empty_reference"] = await t("execute", steps=recipe)
        diag["invalid_recipe"] = await t("execute", steps=[{}])
        if txt:
            hit = (await t("search", question="instancias de GPU para césped", k=1))[0]
            a = dict(id=hit["id"], n=hit["n"])
            checks["video_455s"] = hit["start"] == 455 and hit["url"].endswith(
                "&t=455s"
            )
            ctx = await t("execute", steps=[dict(op="window", args=a)])
            checks["video_context"] = len(ctx["result"]) == 3
            diag["video_timestamps"] = [c["start"] for c in ctx["result"]]
    async with connect(home, curate=True) as t:
        p = await t("propose", **a)
        checks["proposal_created"] = p["status"] == "pending"
        checks["proposal_idempotent"] = p["token"] == (await t("propose", **a))["token"]
        checks["recipe_write_denied"] = denied(
            await t("execute", steps=[dict(op="review", args=dict(a, kind="saved"))])
        )
        checks["non_youtube_denied"] = denied(
            await t("enqueue", url="https://example.com/")
        )
        diag["watch_compact_curate"] = await t("watch", question="skills")
        diag["watch_recipe_compact_curate"] = await t(
            "execute", steps=[dict(op="watch", args={"question": "skills"})]
        )
    async with connect(home, False, True) as t:
        checks["proposal_persisted"] = [row["token"] for row in await t("pending")] == [
            p["token"]
        ]
        await t("watch", question="skills")
        checks["watch_match"] = bool((await t("digest"))[0]["sources"])
        await t("review", **a, kind="saved")
        checks["invalid_segment_denied"] = denied(
            await t("propose", id=a["id"], n=99999)
        )
        checks["resolve_denied"] = denied(
            await t("resolve", token=p["token"], state="inserted")
        )
    async with connect(home, False) as t:
        checks["bookmark_persisted"] = len(await t("bookmarks")) == 1
        checks["watch_persisted"] = len(await t("digest")) == 1
        checks["proposal_denied_full_read"] = denied(await t("propose", **a))
        diag["unknown_id_fragments"] = await t("fragments", id="missing")
        diag["unknown_id_show"] = await t("show", id="missing")
        diag["unknown_operation"] = await t("describe", name="inexistente")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as home:
        asyncio.run(run(home, sys.argv[1] if len(sys.argv) > 1 else None))
    checks["discovery_consistent"] = all(
        not p["unlisted_changes"] for p in stats["profiles"].values()
    )
    checks["missing_reference_actionable"] = (
        "Paso 1" in diag["empty_reference"].get("error", "")
        and "0.0.id" in diag["empty_reference"]["error"]
    )
    checks["invalid_step_actionable"] = "Paso 0" in diag["invalid_recipe"].get(
        "error", ""
    )
    checks["consistent_missing_id"] = (
        diag["unknown_id_fragments"] == diag["unknown_id_show"]
        and "error" in diag["unknown_id_show"]
    )
    checks["describe_recovery"] = "discover" in diag["unknown_operation"].get(
        "error", ""
    )
    stats["summary"] = {"passed": sum(checks.values()), "total": len(checks)}
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    sys.exit(int(not all(checks.values())))
