import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from models import model_catalog as catalog


class Start(unittest.TestCase):
    def started(self, name, *args):
        """The options a model is started with."""
        runner = catalog.LocalRunner()
        with (patch.object(catalog, "server_binary", return_value="/bin/true"), patch.object(catalog.LocalRunner, "stop"),
              patch.object(catalog.subprocess, "Popen") as start, patch.object(catalog, "LOG", Path(self.enterContext(TemporaryDirectory()))/"log")):
            start.return_value.poll.return_value = 1
            with self.assertRaises(catalog.ModelError):
                runner.endpoint(catalog.Model(name, Path(name+".gguf")), *args)
        return start.call_args.args[0]

    def room(self, *args):
        options = self.started("Qwen3.5-9B-Q4_K_M", *args)
        return options[options.index("-c")+1]

    def test_the_game_has_room_for_long_lists_of_options(self):
        self.assertEqual("3072", self.room())

    def test_every_slot_gets_its_own_room(self):
        self.assertEqual("8192", self.room(4))
        self.assertEqual("12288", self.room(4, 3072))

    def test_only_gemma_is_stopped_from_thinking_aloud(self):
        self.assertIn("--reasoning-budget", self.started("gemma-4-E4B-it-Q4_1"))
        self.assertNotIn("--reasoning-budget", self.started("Qwen3.5-9B-Q4_K_M"))


if __name__ == "__main__":
    unittest.main()
