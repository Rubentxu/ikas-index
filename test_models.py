import os
import tempfile
import unittest
from unittest.mock import patch

from ikas_index import Index, Operations
from ikas_index.index import analyze
from ikas_index.models import Gateway


class ModelTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {}, clear=True)
        env.start()
        self.addCleanup(env.stop)
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.index = Index(t.name)
        self.addCleanup(self.index.db.close)
        self.key = self.index.load("examples/demo.srt")["id"]
        self.index.g.chat = "test"

    def test_bad_optional_rows(self):
        with patch.object(
            Gateway,
            "generate",
            return_value=dict(
                summary="Nota",
                points=["Dato"],
                entities=["MCP", {}, ["MCP", 0], ["PDF", 0]],
                relations=[["bad"]],
            ),
        ):
            result = analyze(self.index.g, [(0, 1, "MCP")])
        self.assertEqual(result, ("Nota", ["Dato"], {(0, "mcp")}, set()))

    def test_negation(self):
        passage = "We don't have bread. We use tortillas."
        claim = dict(text="bread", source=1, quote="bread")
        with (
            patch.object(
                self.index,
                "search",
                return_value=[dict(id=self.key, n=0, quote=passage)],
            ),
            patch.object(
                Gateway,
                "generate",
                return_value=dict(
                    claims=[
                        None,
                        dict(claim, source=True),
                        dict(claim, quote="x"),
                        claim,
                    ]
                ),
            ),
        ):
            answer = self.index.ask("Which food?")
        self.assertEqual(answer["mode"], "cited")
        (item,) = answer["claims"]
        self.assertEqual(item["text"], passage)
        self.assertFalse(item["verified_interpretation"])

    def test_translation_keeps_source(self):
        ops = Operations(self.index)
        before = self.index.fragments(self.key)
        with patch.object(
            Gateway, "generate", return_value=dict(translation="Example")
        ):
            item = ops.call("translate", dict(id=self.key, n=0, language="inglés"))
            for k, v in before[0].items():
                self.assertEqual(item[k], v)
            self.assertFalse(item["verified_translation"])
            with self.assertRaises(ValueError):
                self.index.translate(self.key, -1)
        self.assertEqual(before, self.index.fragments(self.key))

    def test_schema_is_opt_in(self):
        with patch.object(
            Gateway,
            "post",
            return_value=dict(choices=[dict(message=dict(content="{}"))]),
        ) as post:
            self.index.g.generate("resume", {})
            self.assertEqual(
                post.call_args.kwargs["response_format"]["type"], "json_object"
            )
            os.environ["IK_SCHEMA"] = "1"
            self.index.g.generate("resume", {}, "analysis")
            self.assertEqual(
                post.call_args.kwargs["response_format"]["json_schema"]["name"],
                "analysis",
            )
