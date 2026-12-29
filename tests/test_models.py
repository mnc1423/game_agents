import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from models.check_model import decide
from models.model_catalog import discover, runner


class CatalogTests(unittest.TestCase):
    @patch("models.model_catalog.urlopen")
    def test_discovery_is_offline(self, mock):
        with TemporaryDirectory() as tmp, patch.dict(os.environ, {
            "HF_HUB_CACHE": tmp, "CAMPFIRE_MODELS": tmp + "/other"
        }), patch("models.model_catalog.QWEN4_DOWNLOAD", Path(tmp) / "staged"):
            root = Path(tmp) / "models--owner--test/snapshots/abc"
            root.mkdir(parents=True)
            for name in ["good.gguf", "mmproj-test.gguf", "part-00001-of-00002.gguf"]:
                (root/name).write_bytes(b"GGUF")
            (root/"bad.gguf").write_bytes(b"bad")
            files = discover()
            self.assertEqual(len(files), 1)
            key = next(iter(files))
            self.assertEqual(files[key].path.name, "good.gguf")
            self.assertNotIn("/", key)
            mock.assert_not_called()
            self.assertIsNone(runner.process)
            (root / "part-00002-of-00002.gguf").write_bytes(b"GGUF")
            self.assertEqual(
                {model.path.name for model in discover().values()},
                {"good.gguf", "part-00001-of-00002.gguf"},
            )

    @patch("models.check_model.urlopen")
    def test_gguf_schema_and_token(self, mock):
        answer = {"action": "join", "line": "Ready?", "knight": "Lead on."}
        mock.return_value.__enter__.return_value.read.return_value = json.dumps(
            {"choices": [{"message": {"content": json.dumps(answer)}}]})
        result = decide("campfire", "fully rested", token="example",
                        base="http://127.0.0.1:12345/v1")
        request = mock.call_args.args[0]
        body = json.loads(request.data)
        self.assertEqual(request.get_header("Authorization"), "Bearer example")
        self.assertEqual(body["response_format"]["type"], "json_schema")
        self.assertNotIn("structured_outputs", body)
        self.assertEqual(result["line"], "Ready?")
