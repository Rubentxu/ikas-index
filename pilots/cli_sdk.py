"""Ejecutar desde la raíz con python3 pilots/cli_sdk.py [/tmp/trans.txt]. No publica texto."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path.cwd()))
from ikas_index import Index, Operations

report = []


def case(name, ok, **evidence):
    report.append(dict(test=name, passed=bool(ok), evidence=evidence))


def cli(*args, payload=None):
    res = subprocess.run(
        [sys.executable, "-m", "ikas_index", *args],
        input=json.dumps(payload) if payload is not None else "",
        capture_output=True,
        text=True,
        timeout=10,
    )
    return res.returncode, json.loads(res.stdout or res.stderr)


def call(op, **args):
    code, data = cli("call", op, payload=args)
    if code:
        raise ValueError(op + ": " + str(data.get("error", "?")))
    return data


for key in list(os.environ):
    if key.startswith("IK_"):
        del os.environ[key]
with tempfile.TemporaryDirectory() as home:
    os.environ.update(
        IK_HOME=home, IK_GLOSSARY="examples/gamedev.json", PYTHONDONTWRITEBYTECODE="1"
    )
    rc, discovery = cli("discover")
    idx = Index()
    local = Operations(idx, "local")
    names = set(discovery["operations"])
    case(
        "discover.cli_sdk",
        not rc and names == set(local.discover()["operations"]),
        version=discovery["version"],
        ops=len(names),
    )
    code, empty = cli("call", "execute", payload={"steps": discovery["example"]})
    case(
        "execute.empty_actionable",
        not code or "step" in str(empty).lower() or "paso" in str(empty).lower(),
        exit=code,
        error=empty.get("error") if isinstance(empty.get("error"), str) else None,
    )
    demo = cli("load", "examples/demo.srt")[1]
    result = call("execute", **json.loads(Path("examples/recipe.json").read_text()))
    case(
        "execute.with_source",
        any(r["start"] == 72.5 for r in result["result"]),
        operations=result["receipt"],
    )
    target = idx.search("MCP y skills", k=1)[0]
    case(
        "search.cli_sdk",
        cli("search", "MCP y skills", "-k", "1")[1] == [target]
        and target["start"] == 72.5,
        top=target["start"],
    )
    case("ask.abstain", idx.ask("Kubernetes")["mode"] == "no_evidence")
    note = "Aprendizaje.md"
    sample = "- [ ] ¿Qué son las skills?\n- [x] ¿Hecho?\n```md\n- [ ] ¿Ejemplo?\n```\n> [!todo]\n> - [ ] ¿Notas?\n"

    def sync(path):
        return call("sync_notes", paths=[path], updates=[dict(path=path, body=sample)])

    first = sync(note)
    second = sync(note)
    moved = sync("Nuevo.md")
    hits = call("recall", question="skills")
    case(
        "notes.incremental",
        first["changed"] == 1
        and second["changed"] == 0
        and moved["removed"] == 1
        and [n["path"] for n in hits["notes"]] == ["Nuevo.md"],
    )
    questions = [q["question"] for q in call("questions")]
    case("questions.ignore_fence", "¿Ejemplo?" not in questions)
    case("questions.callout", "¿Notas?" in questions)
    case("questions.completed", "¿Hecho?" not in questions)
    call("watch", question="skills")
    before = call("digest")[0]["sources"]
    call("review", id=demo["id"], n=1, kind="seen")
    after = call("digest")[0]["sources"]
    case("watch.review", len(before) == 1 and len(after) == 0)
    call("sync_notes", updates=[], paths=[])
    case("notes.removal", not call("recall", question="skills")["notes"])
    srt = Path(home) / "bulk.srt"
    srt.write_text(
        "\n".join(
            f"{i + 1}\n00:00:{i:02d},000 --> 00:00:{i + 1:02d},000\nEjercicio {i}\n"
            for i in range(35)
        )
    )
    bulk = idx.load(srt)
    for n in range(30):
        local.call("review", dict(id=bulk["id"], n=n, kind="seen"))
    for op in ("digest", "playlist"):
        if op == "digest":
            call("watch", question="Ejercicio")
            rows = next(r["sources"] for r in call(op) if r["question"] == "Ejercicio")
        else:
            rows = call(op, question="Ejercicio")["clips"]
        case(op + ".unseen_after_rank30", bool(rows), available=5, returned=len(rows))
    url = "https://www.youtube.com/watch?v=YKhldkWFodg"
    if len(sys.argv) > 1:
        key = cli("load", sys.argv[1], "--url", url)[1]["id"]
        for q, a, b, tag in [
            ("sombras suaves", 78, 100, "soft"),
            ("instancias GPU césped", 455, 470, "gpu"),
            (
                "¿Cómo poner miles de objetos sin perder rendimiento?",
                455,
                470,
                "natural",
            ),
        ]:
            times = [r["start"] for r in idx.search(q)]
            case(
                "video." + tag,
                any(t is not None and a <= t <= b for t in times),
                start_times=times,
            )
    else:
        key = idx.load("examples/demo.srt", url=url)["id"]
    code, reload = cli("load", str(srt), "--url", url)
    case(
        "load.url_conflict",
        code != 0 or reload.get("status") != "cached" or reload.get("conflict"),
        status=reload.get("status"),
        exit=code,
    )
    idx.db.close()
print(
    json.dumps(
        dict(
            passed=sum(r["passed"] for r in report), total=len(report), results=report
        ),
        ensure_ascii=False,
        indent=2,
    )
)

sys.exit(int(not all(r["passed"] for r in report)))
