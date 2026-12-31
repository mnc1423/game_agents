import unittest

from actions import strain
from lab.awareness import stage
from models.agent import options
from simulation import activities as sim, quests
from simulation.perception import perspective


class Strain(unittest.TestCase):
    def save(self, **body):
        db = stage("Knight", **body)
        self.addCleanup(db.close)
        return db

    def body(self, db):
        a = perspective(db, "Knight").attributes
        return a["health"], a["pain"]

    def test_training_while_badly_hurt(self):
        for health, lost, pain in ((100, 0, 3), (50, 0, 3), (49, 10, 18), (35, 10, 18)):
            db = self.save(health=health, pain=0)
            with db:
                event = sim.start(db, "train", "Knight")
            sim.advance(db, event.minute)
            self.assertEqual(self.body(db), (health-lost, pain), health)

    def test_more_tiring_while_badly_hurt(self):
        for health, fatigue in ((80, 20), (35, 30)):
            db = self.save(health=health, fatigue=0)
            with db:
                event = sim.start(db, "train", "Knight")
            sim.advance(db, event.minute)
            self.assertEqual(perspective(db, "Knight").attributes["fatigue"], fatigue)

    def test_labor_costs_less(self):
        db = self.save(health=40, pain=0)
        with db:
            event = sim.start(db, "gather", "Knight")
        sim.advance(db, event.minute)
        self.assertEqual(self.body(db)[0], 36)

    def test_never_fatal(self):
        for health, lost in ((16, -1), (15, 0), (5, 0)):
            self.assertEqual(strain.effects(dict(health=health), "train")["health"], lost)

    def test_goals_and_quests(self):
        self.assertEqual(strain.effects(dict(health=40), "attempt", "training ground"), strain.LABOR)
        self.assertEqual(strain.effects(dict(health=40), "attempt", "library"), {})
        self.assertEqual(strain.effects(dict(health=40), "explore"), strain.LABOR)
        self.assertEqual(strain.effects(dict(health=40), "quest"), strain.TRAINING)
        self.assertIn("With your wounds this also costs you about 10 of your 40 health", quests.condition(self.save(health=40), "Knight"))
        self.assertNotIn("wounds", quests.condition(self.save(health=80), "Knight"))

    def test_light_things_are_free(self):
        self.assertEqual(strain.effects(dict(health=20), "study"), {})
        self.assertEqual(strain.effects(dict(health=20), "rest"), {})

    def test_told_as_a_fact(self):
        text = options(self.save(health=35), "Knight")["train@training ground"][0]
        self.assertIn("costs you about 10 of your 35 health and adds 15 pain and 10 more fatigue", text)
        self.assertNotIn("wounds", options(self.save(health=80), "Knight")["train@training ground"][0])
        self.assertNotIn("wounds", options(self.save(health=35), "Knight")["study@library"][0])


if __name__ == "__main__":
    unittest.main()
