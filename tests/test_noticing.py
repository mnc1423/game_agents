import unittest

from characters.speech import context
from lab.awareness import START, change, stage
from simulation.events import Event
from simulation.perception import move, perspective


class Noticing(unittest.TestCase):
    def setUp(self):
        self.db = stage("Cleric")
        self.addCleanup(self.db.close)
        change(self.db, "Knight", location="camp", health=100, pain=0)
        change(self.db, "Wizard", location="library")

    def travel(self, place, elapsed):
        self.db.execute("UPDATE meta SET value=? WHERE key='minute'", (str(START+elapsed),))
        move(self.db, perspective(self.db, "Knight"), Event(f"trip:{elapsed}", START+elapsed, "train", "Knight", place))

    def notes(self, actor="Cleric"):
        return " ".join(context(self.db, actor)["Situation"])

    def test_reunion(self):
        self.travel("library", 0)
        change(self.db, "Knight", health=40)
        self.assertNotIn("when you last saw them", self.notes("Wizard"))
        self.travel("camp", 300)
        self.assertIn("Knight did not look badly hurt when you last saw them, 5 hours ago.", self.notes())
        self.assertNotIn("did not look", self.notes("Wizard"))
        self.travel("camp", 350)
        self.assertIn("when you last saw them", self.notes())
        self.travel("camp", 360)
        self.assertNotIn("when you last saw them", self.notes())

    def test_recovery_and_expiry(self):
        change(self.db, "Knight", health=40)
        self.travel("library", 0)
        change(self.db, "Knight", health=100)
        self.travel("camp", 2880)
        self.assertIn("Knight looked badly hurt when you last saw them, 2 days ago, and no longer does.", self.notes())
        self.travel("camp", 2881)
        self.assertNotIn("no longer does", self.notes())

    def test_change_while_together(self):
        self.travel("library", 0)
        self.travel("camp", 90)
        change(self.db, "Knight", health=40)
        self.assertNotIn("when you last saw them", self.notes())
