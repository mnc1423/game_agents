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


if __name__ == "__main__":
    unittest.main()
