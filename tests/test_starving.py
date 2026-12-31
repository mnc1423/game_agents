"""A private memory of going very hungry."""
import unittest

from actions import food, starving
from characters.speech import context
from lab.awareness import START, change, stage
from models import agent
from simulation import activities as sim
from simulation.perception import perspective


class Starving(unittest.TestCase):
    def setUp(self):
        self.db = stage("Wizard", hunger=food.DRAIN_FROM)
        self.addCleanup(self.db.close)

    def memories(self):
        return self.db.execute("SELECT observer,source,minute FROM observations WHERE kind='starved' AND subject='Wizard'").fetchall()

    def test_sleep_and_repeat(self):
        with self.db:
            change(self.db, "Wizard", sleepiness=90)
            sim.start(self.db, "sleep", "Wizard")
        sim.advance(self.db, START+359)
        self.assertEqual(self.memories(), [])
        sim.advance(self.db, START+480)
        self.assertEqual(self.memories(), [("Wizard", "self", START+360)])
        with self.db:
            meal = sim.start(self.db, "eat", "Wizard")
        sim.advance(self.db, meal.minute)
        sim.advance(self.db, START+20*60)
        self.assertEqual(len(self.memories()), 2)

    def test_full_and_private(self):
        with self.db:
            change(self.db, "Knight", location="camp", hunger=0)
        sim.advance(self.db, START+360)
        # While they are still starving, their hunger says enough.
        self.assertNotIn("empty store", " ".join(context(self.db, "Wizard")["Situation"]))
        with self.db:
            change(self.db, "Wizard", hunger=0)
            change(self.db, "Knight", hunger=0)
        for name in ("Wizard", "Knight"):
            self.assertEqual("empty store" in " ".join(context(self.db, name)["Situation"]), name == "Wizard")
            self.assertEqual("eat@camp" in agent.options(self.db, name), name == "Wizard")
        count = food.stock(self.db)
        choice = agent.options(self.db, "Wizard")["eat@camp"][0]
        self.assertIn(f"reduces hunger by nothing. Camp has {count} portions left. Others eat from the same store", choice)
        with self.db:
            sim.start(self.db, "eat", "Wizard")
        self.assertEqual(food.stock(self.db), count-1)
        with self.db:
            self.db.execute("UPDATE meta SET value='0' WHERE key='food'")
        sim.advance(self.db, START+390)
        self.assertNotIn("eat@camp", agent.options(self.db, "Wizard"))

    def test_threshold_and_expiry(self):
        with self.db:
            change(self.db, "Wizard", hunger=food.DRAIN_FROM-1)
        sim.advance(self.db, START+360)
        self.assertFalse(self.memories())
        when = START+420
        sim.advance(self.db, when)
        def weight():
            return perspective(self.db, "Wizard").attributes.get("starved", {}).get("weight", 0)
        first = weight()
        sim.advance(self.db, when+1440)
        self.assertGreater(first, weight())
        self.assertGreater(weight(), 0)
        sim.advance(self.db, when+starving.LASTS)
        self.assertNotIn("starved", perspective(self.db, "Wizard").attributes)
        self.assertEqual(len(self.memories()), 1)
