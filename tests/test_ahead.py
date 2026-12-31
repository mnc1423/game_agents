import unittest

from characters.speech import context
from lab.awareness import START, change, stage
from models.why import owner
from simulation import activities, ahead
from simulation.perception import perspective


class Ahead(unittest.TestCase):
    def setUp(self):
        self.db = stage("Ranger", hunger=0, sleepiness=0)
        self.addCleanup(self.db.close)

    def notes(self, hour=9, **attrs):
        change(self.db, "Ranger", **attrs)
        self.db.execute("UPDATE meta SET value=? WHERE key='minute'", (str(START-540+hour*60),))
        return ahead.described(perspective(self.db, "Ranger"), 4)

    def test_costs(self):
        self.assertEqual(self.notes(hunger=39, sleepiness=60), [])
        lines = self.notes(hunger=40, sleepiness=81)
        self.assertEqual(lines[0], "If you do not sleep, your sleepiness will start costing you energy and good mood in about an hour.")
        self.assertIn("energy and good mood in about 6 hours", lines[1])
        self.assertIn(lines[0], context(self.db, "Ranger")["Situation"])
        self.assertNotIn(lines[0], context(self.db, "Knight")["Situation"])
        self.assertEqual(self.notes(hunger=70, sleepiness=85), [])

    def test_stores(self):
        self.db.execute("UPDATE meta SET value='1' WHERE key='food'")
        self.assertEqual(self.notes(17, hunger=60, sleepiness=80),
                         ["Food at camp covers 1 meal for 4 people.", "The market in town closes at 18:00."])
        self.db.execute("INSERT OR REPLACE INTO meta VALUES ('food:Ranger',1)")
        self.assertEqual(self.notes(location="inn", hunger=0, sleepiness=0), [])
        # The notes already say that the food is gone.
        self.db.execute("UPDATE meta SET value='0' WHERE key='food'")
        self.assertEqual(self.notes(location="camp"), [])
        self.db.execute("UPDATE meta SET value='4' WHERE key='food'")
        self.assertEqual(self.notes(location="camp"), [])

    def test_market(self):
        self.assertEqual(self.notes(3), ["The market in town opens at 06:00."])
        self.assertEqual(self.notes(2), [])
        self.assertEqual(self.notes(15), ["The market in town closes at 18:00."])
        self.assertEqual(self.notes(18), [])
        self.assertEqual(self.notes(17, energy=0), [])
        self.assertEqual(self.notes(5, energy=100, coins=0), [])

    def test_sleep(self):
        self.notes(17, fatigue=90, hunger=60)
        activities.start(self.db, "sleep", "Ranger", "camp")
        self.assertNotIn("If you do not", " ".join(context(self.db, "Ranger")["Situation"]))

    def test_topics(self):
        lines = self.notes(hunger=60, sleepiness=81) + self.notes(17, hunger=0, sleepiness=0)
        self.assertEqual([owner("Situation", line, 0)[0] for line in lines],
                         ["sleepiness ahead", "hunger ahead", "market hours"])
