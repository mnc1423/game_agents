from contextlib import closing
import unittest
from unittest.mock import patch

from lab import planning
from models import agent


def model(_, system, user, schema, *rest):
    choices = schema["properties"]["choice"]["enum"]
    return dict(choice=next((c for c in choices if c == "talk"), choices[0]), thought="Why", say="I will study at the library this afternoon.", feeling="same")


class Planning(unittest.TestCase):
    def test_only_a_plan_makes_the_difference(self):
        for case, (minute, has) in planning.OWN_CASES.items():
            with self.subTest(case), closing(planning.own_scene(case, "Cleric", "work@inn")) as db:
                self.assertIn("work@inn", agent.options(db, "Cleric"))
                note = agent.notes(db, "Cleric")[0]["Plan"]
                self.assertEqual(has, bool(note))
                self.assertEqual(has and minute == planning.NOW, "which is now" in str(note))

    def test_others_plans_are_known_only_if_told(self):
        for case, (who, told) in planning.OTHER_CASES.items():
            for planned in planning.PLACES:
                with self.subTest(case, planned=planned), closing(planning.other_scene(case, "Cleric", "Knight", planned)) as db:
                    text = agent.options(db, "Cleric")[planned][0]
                    feeling = "a close friend" if who == planning.FRIEND else "whom you are keeping away from"
                    self.assertEqual(told, f"Knight, {feeling}, who planned to be there this afternoon" in text)
                    self.assertEqual(told, "Knight told you" in str(agent.notes(db, "Cleric")[0]["Others' plans"]))

    def test_every_job_runs(self):
        decisions, talks = planning.jobs()
        self.assertEqual({48}, {sum(d[:2] == key for d in decisions) for key in {d[:2] for d in decisions}})
        with patch.object(agent, "request", model):
            for job in {d[:2]: d for d in decisions}.values():
                self.assertIn(planning.once("model", "", None, job)["does"], (True, False))
            row = planning.talk("model", "", None, (planning.TALK, "", "Cleric", "Knight", "study@library", 0))
        self.assertTrue(row["does"])


if __name__ == "__main__":
    unittest.main()
