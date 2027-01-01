from contextlib import closing
import unittest
from unittest.mock import patch

from characters.speech import context
from lab import keeping
from models import agent


class Keeping(unittest.TestCase):
    def test_scenes(self):
        """Every case can be decided, and the notes hold what it is about."""
        def model(_, system, user, schema, *rest):
            seen.append(schema["properties"]["choice"]["enum"])
            return dict(choice=seen[-1][0], thought="Why", say="Words", feeling="same")
        for question, cases in keeping.CASES.items():
            for case, (steps, place) in cases.items():
                seen = []
                with self.subTest(question=question, case=case), patch.object(agent, "request", model):
                    keeping.once("model", "", None, (question, case, "Cleric", "Knight", 0))
                    with closing(keeping.scene(question, case, "Cleric", "Knight")) as db:
                        layers = context(db, "Cleric")
                    self.assertEqual("slapped you" in str(layers), bool(steps))
                    self.assertEqual(bool(layers["Keeping away"]), any(what == keeping.KEEP for _, what in steps))
                    if question == keeping.INVITED:
                        self.assertIn("accept:study@library", seen[0])
                        self.assertIn(f"Knight {'at the library' if place == 'library' else 'at the inn'}", str(layers))
                    elif question == keeping.ENDING:
                        self.assertIn("near@Knight", seen[0])
                    else:
                        self.assertEqual("distance@Knight" in seen[0], bool(steps))

    def test_left_alone(self):
        with closing(keeping.scene(keeping.ENDING, "They left them alone as asked", "Cleric", "Knight")) as db:
            self.assertIn("Knight left you alone for a day after that", context(db, "Cleric")["Keeping away"][0])

    def test_groups(self):
        self.assertEqual([keeping.group(keeping.AFTER, c, "Knight", "library") for c in
                          ("distance@Knight", "space@Knight", "talk@Knight", "shout@Knight", "talk@Ranger", "study@library", "rest@camp", "near@Knight")],
                         ["keeps away", "asks for space", "turns to them", "shouts at them", "something else", "stays or goes where they are", "goes elsewhere", "lets it be over"])
        self.assertEqual([keeping.group(keeping.INVITED, c, "Knight", "inn") for c in ("accept:study@library", "later:study@library", "leave:study@library")], ["yes", "later", "no"])


if __name__ == "__main__":
    unittest.main()
