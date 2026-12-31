"""A place where someone was badly hurt or lost stays frightening for a while."""
import unittest

from actions import dread
from lab.awareness import START, change, stage
from models import agent
from simulation import activities as sim, fear
from simulation.events import Observation
from simulation.helping import profile
from simulation.perception import perspective, save
from characters.speech import context

GATHER = "gather@forest"


class Dread(unittest.TestCase):
    def save(self, name="Ranger", kind="lost", place="deep forest", ago=600, how="got lost in the forest", **attrs):
        db = stage(name, **attrs)
        self.addCleanup(db.close)
        with db:
            save(db, name, Observation(f"{kind}:1", START-ago, "self", kind, name, None, place, f"{name} {how}"))
        return db

    def places(self, db, name="Ranger"):
        return perspective(db, name).attributes.get("dread", {})

    def notes(self, db, name="Ranger"):
        return " ".join(context(db, name)["Situation"])

    def test_told_and_offered(self):
        db = self.save()
        self.assertIn("The thought of being at the forest frightens you, because you got lost there and were hurt 10 hours ago. You have not been back since.", self.notes(db))
        # The choice stays open. Only the fact stands beside it.
        self.assertIn("This is where you got lost and were hurt 10 hours ago", agent.options(db, "Ranger")[GATHER][0])
        self.assertNotIn("This is where", agent.options(db, "Ranger")["study@library"][0])

    def test_weighs_without_a_model(self):
        scared, calm = self.save(), stage("Ranger")
        self.addCleanup(calm.close)
        def value(db):
            return next(s.total for s in sim.scores_for(db, perspective(db, "Ranger")) if s.kind == "gather")
        self.assertLess(value(scared), value(calm))

    def test_fades(self):
        weights = [self.places(self.save(ago=hours*60))["forest"]["weight"] for hours in (1, 24, 48)]
        self.assertEqual(weights, sorted(weights, reverse=True))
        self.assertEqual(self.places(self.save(ago=dread.LASTS)), {})

    def test_more_for_the_cautious(self):
        self.assertGreater(self.places(self.save("Wizard"), "Wizard")["forest"]["weight"], self.places(self.save("Knight"), "Knight")["forest"]["weight"])

    def test_going_back_helps(self):
        db = self.save()
        before = self.places(db)["forest"]["weight"]
        with db:
            event = sim.start(db, "gather", "Ranger")
        sim.advance(db, event.minute)
        after = self.places(db)["forest"]
        self.assertEqual(after["visits"], 1)
        self.assertLess(after["weight"], before)
        self.assertIn("You have been back once since, and nothing happened.", self.notes(db))

    def test_quests_but_not_camp(self):
        db = self.save(kind="mauled", place="old mine", how="got badly hurt on a quest to drive the wolves out of the old mine")
        self.assertIn("you were badly hurt on a quest to drive the wolves out of the old mine", self.notes(db))
        self.assertNotIn("This is where", agent.options(db, "Ranger")[GATHER][0])
        self.assertEqual(self.places(self.save(kind="mauled", place="camp", how="got badly hurt when wolves attacked the camp")), {})

    def test_private(self):
        db = self.save()
        with db:
            change(db, "Knight", location=profile(db, "Ranger")["location"])
        self.assertNotIn("frightens", self.notes(db, "Knight"))


if __name__ == "__main__":
    unittest.main()
