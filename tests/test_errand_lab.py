"""The scenes in which someone could ask for an errand, with a stand-in for the model."""
import unittest
from unittest.mock import patch

import world
from lab import errands
from models import agent


class ErrandLab(unittest.TestCase):
    def test_everyone_can_ask_in_every_scene(self):
        for name in errands.SCENES:
            for actor in world.PROFILES:
                with self.subTest(name, actor=actor):
                    db = errands.scene(actor, name)
                    self.assertTrue([k for k in agent.options(db, actor) if k.startswith("errand:")])
                    db.close()

    def test_only_the_second_round_has_the_added_facts(self):
        def answer(model, system, user, schema, *_):
            pick = next(c for c in schema["properties"]["choice"]["enum"] if c.startswith("errand:") == ("saves you the walk" in user))
            return dict(choice=pick, thought="So.", say="Hm.")
        with patch.object(agent, "request", answer), patch.object(errands, "EACH", 1), patch("builtins.print"):
            found = errands.measure("m", "http://x", None)
        for name in errands.SCENES:
            self.assertNotIn("asks for an errand", found[errands.PLAIN][name]["did"])
            self.assertEqual(found[errands.ADDED][name]["did"], {"asks for an errand": 4})


if __name__ == "__main__":
    unittest.main()
