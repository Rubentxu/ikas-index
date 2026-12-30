import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ikas_index import Index, source
from ikas_index.operations import Operations

URL = "https://www.youtube.com/watch?v=YKhldkWFodg"


class OperationsTest(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {}, clear=True)
        env.start()
        self.addCleanup(env.stop)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.x = Index(tmp.name)
        self.addCleanup(self.x.db.close)
        self.id = self.x.load("examples/demo.srt")["id"]
        self.ops = Operations(self.x, "local")
        self.call = self.ops.call

    def test_scopes(self):
        for mode in ("read", "curate", "local"):
            o = Operations(self.x, mode)
            for op in o.methods:
                self.assertEqual(o.describe(op)["name"], op)
            self.assertEqual("propose" in o.methods, mode != "read")
            self.assertEqual("load" in o.methods, mode == "local")
            self.assertEqual("sync_notes" in o.methods, mode == "local")
        with self.assertRaises(ValueError):
            self.call("search", dict(question="x", k=True))

    def test_recipe(self):
        steps = self.ops.discover()["example"]
        r = self.call("execute", dict(steps=steps))
        self.assertEqual(r["result"][0]["start"], 8)
        for op in ("execute", "sync_notes", "propose", "rebuild"):
            with self.assertRaises(ValueError):
                self.call("execute", dict(steps=[dict(op=op)]))

    def test_review(self):
        args = dict(id=self.id, n=1)
        self.call("review", dict(args, kind="saved", value="mía"))
        self.assertEqual(self.call("bookmarks", {})[0]["annotation"], "mía")
        self.call("watch", dict(question="skills"))
        self.assertEqual(len(self.call("digest", {})[0]["sources"]), 1)
        self.call("review", dict(args, kind="seen"))
        self.assertFalse(self.call("digest", {})[0]["sources"])
        self.call("watch", dict(question="skills", remove=True))
        self.assertFalse(self.call("digest", {}))

    def test_budget(self):
        self.assertEqual(
            self.call("playlist", dict(question="MCP", seconds=6))["seconds"], 5
        )
        self.call("review", dict(id=self.id, n=0, kind="hidden"))
        self.assertFalse(
            self.call("playlist", dict(question="MCP", seconds=6))["clips"]
        )

    def test_notes(self):
        def sync(path):
            return self.call(
                "sync_notes",
                dict(
                    paths=[path], updates=[dict(path=path, body="iluminación natural")]
                ),
            )

        self.assertEqual(sync("a.md")["changed"], 1)
        self.assertEqual(sync("a.md")["changed"], 0)
        self.assertEqual(sync("b.md")["removed"], 1)
        self.assertEqual(
            self.call("recall", dict(question="iluminacion"))["notes"][0]["path"],
            "b.md",
        )
        self.call("sync_notes", dict(paths=[], updates=[]))
        self.assertFalse(self.call("recall", dict(question="iluminacion"))["notes"])

    def test_queue(self):
        j = self.call("enqueue", dict(url=URL))["job"]
        self.call("enqueue", dict(url=URL + "&list=other"))
        self.assertEqual(len(self.call("jobs", {})), 1)
        self.call("control", dict(job=j, action="cancel"))
        self.assertEqual(self.call("work", {})["state"], "idle")
        self.call("control", dict(job=j, action="resume"))
        with patch.object(self.x, "ingest", return_value=dict(status="preview_only")):
            self.assertEqual(self.call("work", {})["state"], "partial")
        self.call("control", dict(job=j, action="resume"))
        with patch.object(self.x, "ingest", side_effect=RuntimeError("offline")):
            self.assertEqual(self.call("work", {})["state"], "failed")

    def test_proposal(self):
        args = dict(id=self.id, n=0)
        token = self.call("propose", args)["token"]
        self.call("propose", args)
        self.assertEqual(len(self.call("pending", {})), 1)
        self.call("resolve", dict(token=token, state="inserted"))
        self.assertFalse(self.call("pending", {}))

    def test_docs(self):
        p = self.x.home / "x.vtt"
        p.write_text("WEBVTT\n\n00:01.100 --> 00:03.400\nHola <b>mundo</b>")
        self.assertEqual(source.read_document(p), [(1.1, 3.4, "Hola mundo")])
        p = p.with_suffix(".md")
        p.write_text("Un documento\n\nOtro párrafo")
        self.assertEqual(self.x.load(p)["fragments"], 2)

    def test_captions(self):
        def fake(*args):
            out = Path(args[args.index("-o") + 1]).parent / "track.es.json3"
            out.write_text(
                json.dumps(
                    dict(
                        events=[
                            dict(
                                tStartMs=1000,
                                dDurationMs=2000,
                                segs=[dict(utf8="Hola")],
                            )
                        ]
                    )
                )
            )

        os.environ["IK_SUB_LANG"] = "es"
        with (
            patch.object(source, "run", side_effect=fake),
            patch.object(
                source,
                "metadata",
                return_value=dict(
                    url=URL, id="YKhldkWFodg", title="Demo", channel="Local", duration=5
                ),
            ),
            patch.object(source, "audio", side_effect=AssertionError),
        ):
            self.assertEqual(self.x.ingest(URL)["via"], "subtitles")

    def test_cards(self):
        args = dict(id=self.id, n=0)
        self.call("card", dict(args, prompt="¿Qué permite MCP?"))
        self.assertEqual(self.call("due", {})[0]["answer"]["start"], 8)
        self.assertEqual(self.call("grade", dict(args, remembered=True))["days"], 1)
        self.assertFalse(self.call("due", {}))

    def test_questions(self):
        self.call(
            "sync_notes",
            dict(
                paths=["p.md"],
                updates=[dict(path="p.md", body="- [ ] ¿Qué es MCP?\n- [x] ¿Otra?")],
            ),
        )
        self.assertEqual(
            self.call("questions", {}), [dict(path="p.md", question="¿Qué es MCP?")]
        )

    def test_compare(self):
        path = self.x.home / "b.md"
        path.write_text("SQLite y colecciones")
        other = self.x.load(path)["id"]
        diff = self.call("compare", dict(left=self.id, right=other))
        self.assertEqual(diff["common"][0]["term"], "sqlite")
        self.assertEqual(self.call("related", dict(id=self.id, n=2))[0]["id"], other)

    def test_markdown_is_inert(self):
        p = self.x.home / "note.md"
        p.write_text("![[secret]] <img src=bad> [click](https://example.org)")
        md = self.x.note(self.x.load(p)["id"])
        self.assertNotIn("![[secret]]", md)
        self.assertNotIn("<img", md)

    def test_questions_tasks_and_quotes(self):
        body = "1. [ ] ¿Primera? #leer ^xy\n> 2) [ ] ¿Otra? 📅 2027-01-02\n~~~md\n- [ ] ¿Ejemplo?\n~~~\n- [x] ¿Hecho?"
        self.call(
            "sync_notes", dict(paths=["q.md"], updates=[dict(path="q.md", body=body)])
        )
        self.assertEqual(
            [x["question"] for x in self.call("questions", {})], ["¿Primera?", "¿Otra?"]
        )

    def test_empty_reference(self):
        with self.assertRaisesRegex(ValueError, "Paso 1: Referencia"):
            self.call(
                "execute",
                dict(
                    steps=[
                        {"op": "search", "args": {"question": "zzzzzz"}},
                        {"op": "show", "args": {"id": {"ref": "0.0.id"}}},
                    ]
                ),
            )

    def test_bookmark_preserves_annotation(self):
        args = dict(id=self.id, n=0, kind="saved")
        self.call("review", dict(args, value="No perder"))
        self.call("review", args)
        self.assertEqual(self.call("bookmarks", {})[0]["annotation"], "No perder")
