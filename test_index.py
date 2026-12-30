import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import patch

from ikas_index import Index, source


class Fixture(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/v1/embeddings":
            result = dict(
                data=[
                    dict(
                        index=i,
                        embedding=[1, 0] if "MCP" in s or "protocolo" in s else [0, 1],
                    )
                    for i, s in enumerate(data["input"])
                ]
            )
        else:
            prompt = json.loads(data["messages"][1]["content"])
            if "question" in prompt:
                value = dict(
                    claims=[
                        dict(text="Prueba", source=1, quote="MCP"),
                        dict(text="Incorrecto", source=1, quote="inventado"),
                        dict(text="Incorrecto", source=80, quote="MCP"),
                    ]
                )
            else:
                value = dict(
                    summary="Resumen",
                    points=["Prueba"],
                    entities=[["MCP", 0], ["SQLite", 2]],
                    relations=[
                        ["MCP", "expone", "herramientas", 0],
                        ["MCP", "usa", "inventado", 0],
                    ],
                )
            result = dict(choices=[dict(message=dict(content=json.dumps(value)))])
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(result).encode())


class Tests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = patch.dict(os.environ, {"IK_HOME": tmp.name}, clear=True)
        env.start()
        self.addCleanup(env.stop)
        self.x = Index()
        self.addCleanup(self.x.db.close)
        self.path = "examples/demo.srt"
        self.id = self.x.load(self.path)["id"]

    def test_demo(self):
        self.assertEqual(
            self.x.ask("¿Qué dijeron sobre MCP y skills?")["sources"][0]["start"], 72.5
        )
        self.assertFalse(self.x.search("kubernetes"))
        self.assertIn("[[mcp]]", self.x.note(self.id))
        self.assertEqual(self.x.srt(self.id), Path(self.path).read_text().strip())

    def test_cached(self):
        self.assertEqual(self.x.load(self.path)["status"], "cached")
        self.assertEqual(len(self.x.list()), 1)

    def test_txt(self):
        p = self.x.home / "test.txt"
        p.write_text("Ejemplo de frase")
        key = self.x.load(p)["id"]
        with self.assertRaises(ValueError):
            self.x.srt(key)

    def test_url(self):
        self.x.load(self.path, url="https://youtu.be/abcdefghijk")
        self.assertTrue(
            any((x["url"] or "").endswith("&t=72s") for x in self.x.search("skills"))
        )

    def test_gateway(self):
        with HTTPServer(("127.0.0.1", 0), Fixture) as http:
            threading.Thread(target=http.serve_forever, daemon=True).start()
            try:
                os.environ.update(
                    IK_CHAT="mock",
                    IK_EMBED="vectors",
                    IK_URL=f"http://127.0.0.1:{http.server_port}/v1",
                )
                x = Index()
                self.addCleanup(x.db.close)
                self.assertEqual(x.rebuild(self.id)["relations"], 1)
                self.assertEqual(len(x.graph("MCP")["relations"]), 1)
                self.assertEqual(len(x.ask("protocolo")["claims"]), 1)
                self.assertEqual(x.search("protocolo")[0]["start"], 8)
            finally:
                http.shutdown()

    def test_privacy(self):
        os.environ["IK_URL"] = "https://example.com"
        with self.assertRaises(ValueError):
            Index()
        with self.assertRaises(ValueError):
            source.youtube("https://youtube.com.example.org")

    def test_retry(self):
        meta = dict(
            id="abcdefghijk",
            title="Demo",
            channel="Canal",
            duration=33,
            url="https://youtu.be/abcdefghijk",
        )

        def fake(*args):
            Path(args[args.index("-o") + 1].replace("%(ext)s", "mp3")).write_bytes(
                b"demo"
            )

        with (
            patch.object(source, "metadata", return_value=meta),
            patch.object(source, "run", side_effect=fake) as dl,
            patch.object(source, "transcribe", return_value=[(0, 1, "Hola")]) as stt,
        ):
            with patch.object(self.x.g, "vectors", side_effect=RuntimeError):
                with self.assertRaises(RuntimeError):
                    self.x.ingest(meta["url"])
            self.assertFalse(self.x.exists(meta["id"]))
            self.assertEqual(self.x.ingest(meta["url"])["status"], "indexed")
            self.assertEqual(self.x.ingest(meta["url"])["status"], "cached")
            self.assertEqual((dl.call_count, stt.call_count), (1, 1))

    def test_rollback(self):
        self.x.db.execute(
            "CREATE TRIGGER broken BEFORE INSERT ON fragment BEGIN SELECT RAISE(ABORT,'fallo'); END"
        )
        with self.assertRaises(Exception):
            self.x.rebuild(self.id)
        self.assertEqual(len(self.x.fragments(self.id)), 3)

    def test_stdio(self):
        requests = [
            ("initialize", {}),
            ("tools/list", {}),
            ("tools/call", dict(name="ask", arguments=dict(question="skills"))),
            ("tools/call", dict(name="ingest")),
        ]
        stream = "".join(
            json.dumps(dict(id=i, jsonrpc="2.0", method=m, params=p)) + "\n"
            for i, (m, p) in enumerate(requests)
        )
        result = subprocess.check_output(
            [sys.executable, "-m", "ikas_index", "mcp"], text=True, input=stream
        )
        init, tools, answer, err = map(json.loads, result.splitlines())
        self.assertIn("serverInfo", init["result"])
        self.assertTrue(
            {"search", "execute", "discover", "recall", "playlist", "ask"}
            <= {x["name"] for x in tools["result"]["tools"]}
        )
        self.assertIn("72.5", answer["result"]["content"][0]["text"])
        self.assertIn("error", err)

    def test_chapters_only(self):
        doc = dict(
            id="YKhldkWFodg",
            title="Demo",
            channel="Canal",
            url="https://www.youtube.com/watch?v=YKhldkWFodg",
            chapters=[dict(start=48, label="Iluminación", kind="chapter")],
        )
        with (
            patch.object(
                source,
                "metadata",
                side_effect=PermissionError("youtube_login_required"),
            ),
            patch("ikas_index.preview.fetch", return_value=doc),
        ):
            self.assertEqual(
                self.x.ingest(doc["url"] + "&list=test&index=84")["status"],
                "preview_only",
            )
        self.assertFalse(self.x.exists(doc["id"]))
        r = self.x.ask("iluminacion")
        self.assertEqual(r["mode"], "navigation_only")
        self.assertEqual(r["claims"], [])
        self.assertEqual(r["chapters"][0]["start"], 48)
        self.x.load(self.path, url=doc["url"])
        self.assertEqual(self.x.previews()[0]["status"], "indexed")
        self.assertEqual(self.x.ingest(doc["url"])["status"], "cached")

    def test_timed_text(self):
        path = self.x.home / "real-format.txt"
        path.write_text("0:00\nIntro\n1:18\nsoft shadows\n[1:34] ambient occlusion")
        self.assertEqual(
            source.parse(path),
            [
                (0, 78, "Intro"),
                (78, 94, "soft shadows"),
                (94, None, "ambient occlusion"),
            ],
        )

    def test_language(self):
        os.environ["IK_GLOSSARY"] = "examples/gamedev.json"
        x = Index()
        self.addCleanup(x.db.close)
        path = x.home / "en.txt"
        path.write_text("1:18 soft shadows\n1:34 ambient occlusion")
        x.load(path)
        self.assertEqual(x.search("OCLUSION ambiental")[0]["start"], 94)
        self.assertEqual(x.ask("Kubernetes")["mode"], "no_evidence")

    def test_single_video(self):
        from ikas_index.preview import canonical

        self.assertEqual(
            canonical("https://www.youtube.com/watch?v=YKhldkWFodg&list=abc&index=84"),
            ("YKhldkWFodg", "https://www.youtube.com/watch?v=YKhldkWFodg"),
        )
        with self.assertRaises(ValueError):
            canonical("https://www.youtube.com/playlist?list=abc")

    def test_reject_wrong_video(self):
        from ikas_index.preview import parse_page

        with self.assertRaises(ValueError):
            parse_page(
                "https://youtu.be/YKhldkWFodg",
                '"currentVideoEndpoint":{"watchEndpoint":{"videoId":"abcdefghijk"}}',
            )

    def test_chapter_parser(self):
        from ikas_index.preview import chapters

        self.assertEqual(
            [
                x["start"]
                for x in chapters("0:00 Intro\n0:48 Light\n0:48 duplicate\n1:02:09 End")
            ],
            [0, 48, 3729],
        )
