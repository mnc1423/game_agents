import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from lab import saving


class Saving(unittest.TestCase):
    def test_another_model_never_writes_over_the_first(self):
        with TemporaryDirectory() as folder:
            path = Path(folder)/"cases.json"
            self.assertEqual(path, saving.place(path, SimpleNamespace(label="Qwen3.5-9B-Q4_K_M · lmstudio-community · 5.63 GB")))
            other = saving.place(path, SimpleNamespace(label="gemma-4-E4B-it-Q4_1 · unsloth · 5.07 GB"))
            self.assertEqual(Path(folder)/"gemma-4-e4b-it-q4-1"/"cases.json", other)
            self.assertTrue(other.parent.is_dir())

    def test_every_model_is_found_and_a_missing_run_stays_empty(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root/"work-cases.json").write_text(json.dumps(dict(model="Qwen · a · 1 GB", tries=24, clear=10, cases={"slot": {}})))
            (root/"blocking.json").write_text(json.dumps(dict(model="Qwen · a · 1 GB", found={"Among things to do": {}}, decisions=[1])))
            (root/"exaone").mkdir()
            (root/"exaone"/"blocking.json").write_text(json.dumps(dict(model="EXAONE · b · 2 GB", found={})))
            (root/"empty").mkdir()
            first, second = saving.everything(root/"work-cases.json")
        self.assertEqual(("", "Qwen", {"slot": {}}), (first["id"], first["model"], first["cases"]))
        self.assertNotIn("decisions", first)
        self.assertEqual(("exaone", "EXAONE", {}), (second["id"], second["model"], second["cases"]))


if __name__ == "__main__":
    unittest.main()
