"""MCP stdio, perfiles de lectura y curación."""

import json
import os
import sys

from .operations import Operations


def dispatch(ops, msg):
    method = msg.get("method")
    if "id" not in msg:
        return
    reply = dict(jsonrpc="2.0", id=msg["id"])
    p = msg.get("params", {})
    names = ops.methods.keys()
    if os.getenv("IK_MCP_COMPACT") == "1":
        names = sorted(
            set(names)
            & {"discover", "describe", "execute", "search", "ask", "propose", "enqueue"}
        )
    if method == "initialize":
        ver = p.get("protocolVersion")
        reply["result"] = dict(
            protocolVersion=ver
            if ver in ["2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25"]
            else "2025-06-18",
            capabilities={"tools": {}},
            serverInfo=dict(name="ikas-index", version="0.4.0"),
        )
    elif method == "ping":
        reply["result"] = {}
    elif method == "tools/list":
        reply["result"] = dict(tools=[ops.describe(n) for n in names])
    elif method == "tools/call":
        name, args = p.get("name"), p.get("arguments", {})
        if name not in names:
            reply["error"] = dict(code=-32602, message="Herramienta no disponible")
        else:
            try:
                result = ops.call(name, args)
                if name == "discover":
                    recipes = sorted(
                        n
                        for n in ops.methods
                        if n != "execute"
                        and ops.describe(n)["annotations"]["readOnlyHint"]
                    )
                    result.update(
                        direct_operations=sorted(names),
                        recipe_operations=recipes,
                        operations=sorted(set(names) | set(recipes)),
                    )
                reply["result"] = dict(
                    content=[
                        dict(type="text", text=json.dumps(result, ensure_ascii=False))
                    ],
                    structuredContent=dict(data=result),
                    isError=False,
                )
            except Exception as exc:
                reply["result"] = dict(
                    content=[dict(type="text", text=str(exc))], isError=True
                )
    else:
        reply["error"] = dict(code=-32601, message="Método desconocido")
    return reply


def serve(index):
    ops = Operations(index, "curate" if os.getenv("IK_MCP_CURATE") == "1" else "read")
    for line in sys.stdin:
        try:
            msg = json.loads(line)
            reply = dispatch(ops, msg)
        except Exception:
            reply = dict(
                jsonrpc="2.0",
                id=None,
                error=dict(code=-32600, message="Solicitud inválida"),
            )
        if reply:
            print(json.dumps(reply), flush=True)
