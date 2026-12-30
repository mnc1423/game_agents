import unittest
from unittest.mock import patch

from characters.speech import context
from lab.awareness import START, change, stage
from models import agent
from simulation import activities as sim, goals, social
from simulation.events import Event
from simulation.helping import helpable
from simulation.perception import move, perspective


class Seeking(unittest.TestCase):
    def setUp(self):
        self.db = stage("Cleric", compassion=100)
        self.addCleanup(self.db.close)
        with self.db:
            change(self.db, "Knight", location="camp", health=45)
            goals.later(self.db, "Cleric", START)

    def travel(self, name, place):
        with self.db:
            view = perspective(self.db, name)
            move(self.db, view, Event(f"trip:{name}:{view.minute}", view.minute, "look", name, place))

    def options(self):
        return agent.options(self.db, "Cleric")

    def scores(self):
        return [s.kind for s in social.scores(self.db, perspective(self.db, "Cleric"))]

    def test_seen_only(self):
        self.travel("Knight", "library")
        key = "look:tend@Knight"
        self.assertIn(key, self.options())
        self.assertIn(key, self.scores())
        before = self.options(), self.scores(), context(self.db, "Cleric")
        with self.db:
            change(self.db, "Knight", health=100, hunger=100, fatigue=90)
            change(self.db, "Wizard", health=30)
        self.assertEqual(before, (self.options(), self.scores(), context(self.db, "Cleric")))
        self.assertNotIn("look:tend@Wizard", self.options())
        with self.db:
            change(self.db, "Cleric", health=29)
        self.assertNotIn(key, self.options())
        self.assertNotIn(key, self.scores())

    def test_hunger_and_fatigue(self):
        db = self.db
        with db:
            change(db, "Knight", health=100, hunger=60)
            change(db, "Wizard", location="camp", fatigue=60)
        self.travel("Cleric", "library")
        self.assertIn("look:feed@Knight", self.options())
        self.assertIn("look:feed@Wizard", self.scores())
        self.assertIn("Knight looked hungry", str(context(db, "Cleric")))
        with db:
            db.execute("UPDATE meta SET value=0 WHERE key='food'")
        self.assertIn("look:feed@Knight", self.options())
        self.travel("Cleric", "camp")
        self.assertFalse(helpable(db, "Cleric"))
        self.travel("Cleric", "inn")
        self.assertNotIn("look:feed@Knight", self.options())

    def test_remembers_own_recent_help(self):
        db = self.db
        with db:
            change(db, "Knight", pride=0)
            self.assertTrue(sim.talk(db, "Cleric", "Knight", social, "", aid="tend"))
        sim.advance(db, START+30)
        self.travel("Knight", "library")
        self.assertNotIn("look:tend@Knight", self.options())

    def test_asleep_during_departure(self):
        with self.db:
            change(self.db, "Cleric", sleepiness=75)
            sim.start(self.db, "sleep", "Cleric", "camp")
        self.travel("Knight", "library")
        sim.advance(self.db, START+240)
        self.assertFalse(self.db.execute("SELECT 1 FROM observations WHERE observer='Cleric' AND subject='Knight' AND kind='signs'").fetchone())
        sim.advance(self.db, START+480)
        self.assertNotIn("look:tend@Knight", self.options())
        self.assertNotIn("Knight looked", str(context(self.db, "Cleric")))

    def test_expiry(self):
        self.travel("Knight", "library")
        sim.advance(self.db, START+241)
        self.assertNotIn("look:tend@Knight", self.options())
        self.assertNotIn("look:tend@Knight", self.scores())
        self.assertNotIn("Knight looked", str(context(self.db, "Cleric")))

    def test_wrong_destination_and_limit(self):
        db = self.db
        self.travel("Knight", "library")
        self.travel("Knight", "inn")
        with db, patch.object(agent, "request", return_value=dict(
                choice="look:tend@Knight", thought="He was hurt.", say="Where is he?")):
            sim.choose_next(db, "Cleric", agent.Mind("local", ""))
        self.assertEqual(perspective(db, "Cleric").location, "library")
        self.assertFalse(helpable(db, "Cleric"))
        self.assertNotIn("look:tend@Knight", self.options())
        sim.advance(db, START+359)
        self.travel("Knight", "library")
        self.travel("Knight", "camp")
        self.assertNotIn("look:tend@Knight", self.options())
        sim.advance(db, START+360)
        self.assertIn("look:tend@Knight", self.options())

    def test_scores_and_current_signs(self):
        db = self.db
        self.travel("Knight", "library")
        with db:
            change(db, "Knight", health=100)
            db.execute("UPDATE meta SET value=1 WHERE key='autonomous'")
            sim.choose_next(db, "Cleric")
        self.assertEqual(perspective(db, "Cleric").location, "library")
        self.assertNotIn("tend@Knight", self.options())
        self.assertFalse(helpable(db, "Cleric"))

    def test_can_offer_on_arrival(self):
        db = self.db
        self.travel("Knight", "library")
        with db:
            db.execute("UPDATE meta SET value=1 WHERE key='autonomous'")
            sim.choose_next(db, "Cleric")
        self.assertIn("tend@Knight", self.options())
        sim.advance(db, START+10)
        self.assertTrue(db.execute("SELECT 1 FROM journal WHERE note LIKE '%offer Knight help%'").fetchone())
