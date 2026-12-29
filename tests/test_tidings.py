import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

import world
from actions import celebrating, grieving
from characters.speech import context
from lab.awareness import NAMES, START, change, stage
from models import agent
from simulation import activities as sim, happenings, letters
from simulation.helping import helpable, requests
from simulation.knowledge import news, open_promises, share
from simulation.perception import perspective
from tests.test_helping import TABLES, Plan

GO = "attend festival@town"


class Tidings(unittest.TestCase):
    def setUp(self):
        self.db = stage("Wizard")
        self.addCleanup(self.db.close)

    def change(self, name, **values):
        with self.db:
            change(self.db, name, **values)

    def attrs(self, name="Wizard"):
        return perspective(self.db, name).attributes

    def text(self, name="Wizard", layer="Situation"):
        return " ".join(context(self.db, name)[layer])

    def kinds(self, name):
        return {k for k, in self.db.execute("SELECT kind FROM observations WHERE observer=?", (name,))}

    def told(self, teller, listener, kind):
        self.change(listener, location=self.attrs(teller)["location"])
        minute = perspective(self.db, teller).minute
        with self.db:
            key, = self.db.execute("SELECT id FROM observations WHERE observer=? AND kind=?", (teller, kind)).fetchone()
            share(self.db, teller, listener, key, minute, "camp")


class Festival(Tidings):
    def setUp(self):
        super().setUp()
        for name in NAMES:
            self.change(name, location="inn", fatigue=10, energy=90)
        with self.db:
            happenings.trigger(self.db, "festival")
        self.opens = celebrating.first_evening(START)

    def evening(self, *names, minute=0):
        """Everyone is fit and at camp when it opens, and these go."""
        sim.advance(self.db, self.opens+minute)
        for name in NAMES:
            self.change(name, location="camp", fatigue=10, energy=90, health=100, hunger=10, sleepiness=10, loneliness=20, mood=50)
        with self.db:
            for name in names:
                sim.start(self.db, celebrating.KIND, name)

    def agree(self):
        with self.db:
            sim.talk(self.db, "Wizard", "Knight", Plan("invite:"+GO, "later:"+GO, "end"), "")

    def test_at_least_a_day_ahead(self):
        for minute in range(0, 3000, 10):
            opens = celebrating.first_evening(minute)
            self.assertEqual(opens % 1440, celebrating.OPENS)
            self.assertTrue(1440 <= opens-minute < 2880)
        with self.assertRaises(ValueError), self.db:
            happenings.trigger(self.db, "festival")

    def test_only_some_hear_of_it(self):
        db = stage("Wizard")
        self.addCleanup(db.close)
        with db:
            change(db, "Knight", location="town")
            happenings.trigger(db, "festival")
        self.assertIn("festival", perspective(db, "Knight").attributes)
        self.assertNotIn("festival", perspective(db, "Wizard").attributes)

    def test_not_before_it_opens(self):
        self.assertIn("A festival opens in town in 33 hours", self.text())
        self.assertNotIn(GO, agent.options(self.db, "Wizard"))
        self.assertIn("the festival has not opened yet", agent.limits(self.db, "Wizard"))
        self.evening()
        self.assertIn(GO, agent.options(self.db, "Wizard"))
        self.assertIn("is on until 22:00", self.text())
        self.evening(minute=121)
        self.assertNotIn(GO, agent.options(self.db, "Wizard"))

    def test_the_model_reads_plans_for_later(self):
        a = self.attrs() | dict(minute=START)
        for verb in ("invite", "later", "refuse"):
            self.assertIn("festival", agent.meaning(f"{verb}:{GO}", "Knight", True, {}, a))
            self.assertNotIn("attend festival", agent.meaning(f"{verb}:{GO}", "Knight", True, {}, a))

    def test_going_together_keeps_the_promise(self):
        self.agree()
        self.assertTrue(open_promises(self.db, "Knight", START))
        self.assertIn("you would go to the festival together", self.text(layer="Promises"))
        self.assertFalse([k for k in agent.options(self.db, "Wizard") if "attend festival" in k])
        self.evening()
        self.assertIn("keep:attend festival@Knight@town", agent.options(self.db, "Wizard"))
        before = perspective(self.db, "Wizard").relationships["Knight"]["friendship"]
        with self.db:
            sim.start(self.db, celebrating.KIND, "Wizard")
            sim.start(self.db, celebrating.KIND, "Knight")
        sim.advance(self.db, self.opens+celebrating.LASTS+10)
        self.assertGreater(perspective(self.db, "Wizard").relationships["Knight"]["friendship"], before)
        self.assertGreater(self.attrs()["mood"], 50)
        self.assertEqual(self.attrs()["location"], "camp")
        self.assertFalse(self.kinds("Wizard") & {"stoodup", "missed", "leftout"})
        self.assertFalse(open_promises(self.db, "Wizard", self.opens+celebrating.LASTS+10))
        self.assertIn("You went to the festival in town with Knight", self.text(layer="Memories"))

    def test_left_out(self):
        self.agree()
        self.evening("Wizard", "Knight")
        sim.advance(self.db, self.opens+130)
        before = self.attrs("Cleric")
        self.told("Knight", "Cleric", "attended")
        after = self.attrs("Cleric")
        self.assertGreater(after["loneliness"], before["loneliness"])
        self.assertLess(after["mood"], before["mood"])
        self.assertIn("Knight went to the festival without asking you just now.", self.text("Cleric", "Memories"))
        # Hearing it a second time from someone else changes nothing.
        self.told("Wizard", "Cleric", "attended")
        self.assertEqual(self.attrs("Cleric")["loneliness"], after["loneliness"])

    def test_nobody_asked_is_left_out(self):
        with self.db:
            sim.talk(self.db, "Wizard", "Cleric", Plan("invite:"+GO, "refuse:"+GO, "end"), "")
        self.evening("Wizard", "Knight")
        sim.advance(self.db, self.opens+130)
        self.told("Wizard", "Cleric", "attended")
        self.assertNotIn("leftout", self.kinds("Cleric"))

    def test_going_alone_leaves_nobody_out(self):
        self.evening("Wizard")
        sim.advance(self.db, self.opens+130)
        self.told("Wizard", "Cleric", "attended")
        self.assertNotIn("leftout", self.kinds("Cleric"))

    def test_stood_up(self):
        self.agree()
        self.evening("Wizard")
        sim.advance(self.db, self.opens+celebrating.LASTS+10)
        self.assertIn("Knight did not come to the festival with you as agreed", self.text(layer="Memories"))
        self.assertIn("You did not come to the festival with Wizard as agreed", self.text("Knight", "Memories"))
        self.assertLess(perspective(self.db, "Wizard").warmth["Knight"], 0)

    def test_neither_came(self):
        self.agree()
        sim.advance(self.db, self.opens+celebrating.LASTS+10)
        for name in ("Wizard", "Knight"):
            self.assertIn("missed", self.kinds(name))
            self.assertNotIn("stoodup", self.kinds(name))

    def test_a_storm_is_nobodys_fault(self):
        self.agree()
        with self.db:
            self.db.execute("INSERT INTO meta VALUES ('weather',?)", (f'{{"phase":"storm","id":"storm:{START}","since":{START}}}',))
        sim.advance(self.db, self.opens+celebrating.LASTS+10)
        self.assertFalse(self.kinds("Wizard") & {"stoodup", "missed"})


class Letter(Tidings):
    def setUp(self):
        super().setUp()
        self.change("Knight", location="camp")
        with self.db:
            letters.deliver(self.db, "Wizard", START, 0)

    def test_private_until_told(self):
        self.assertIn("You got a letter from home: the house where you grew up has burned down.", self.text())
        self.assertIn("you have told nobody", self.text())
        self.assertIn("grieving", self.text(layer="Feelings"))
        everything = " ".join(line for layer in context(self.db, "Knight").values() for line in layer)
        self.assertIn("looks downcast", everything)
        self.assertIn("You do not know why Wizard looks downcast.", everything)
        self.assertNotIn("burned", everything)
        self.assertNotIn("letter", everything)
        self.assertFalse([t for t in news(self.db, "Knight", "Wizard", START).values() if "letter" in t])

    def test_telling_helps(self):
        self.told("Wizard", "Knight", "letter")
        self.assertEqual(self.attrs()["grief"], grieving.STARTS-grieving.TELLING)
        self.assertIn("You have told Knight.", self.text())
        self.assertIn("burned", self.text("Knight", "Memories"))
        self.assertNotIn("You do not know why", self.text("Knight"))
        # Passing it on does nothing for the one who grieves.
        self.told("Knight", "Cleric", "letter")
        self.assertEqual(self.attrs()["grief"], grieving.STARTS-grieving.TELLING)

    def test_company(self):
        self.assertIn("comfort", helpable(self.db, "Knight")["Wizard"])
        self.assertIn("comfort", requests(self.db, "Wizard")["Knight"])
        lonely = self.attrs()["loneliness"]
        with self.db:
            self.assertTrue(sim.talk(self.db, "Knight", "Wizard", Plan("help:comfort", "accept:comfort"), "", "comfort"))
        sim.advance(self.db, START+30)
        self.assertEqual(self.attrs()["grief"], grieving.STARTS-10)
        self.assertLess(self.attrs()["loneliness"], lonely)
        self.assertNotIn("comfort", helpable(self.db, "Knight").get("Wizard", ()))

    def test_it_passes_within_days(self):
        sim.advance(self.db, START+6*1440)
        self.assertEqual(self.attrs()["grief"], 0)
        self.assertNotIn("grieving", self.text(layer="Feelings"))

    def test_one_at_a_time_and_only_to_someone_awake(self):
        with self.assertRaises(ValueError), self.db:
            happenings.trigger(self.db, "letter")
        db = stage("Wizard")
        self.addCleanup(db.close)
        with db:
            for name in NAMES:
                change(db, name, location="camp", sleepiness=90, fatigue=80)
                sim.start(db, "sleep", name)
        with self.assertRaises(ValueError), db:
            happenings.trigger(db, "letter")


class Repeatable(unittest.TestCase):
    def test_same_result_in_small_steps_and_after_restarts(self):
        def copy(db):
            fresh = sqlite3.connect(":memory:")
            self.addCleanup(fresh.close)
            fresh.deserialize(db.serialize())
            return fresh

        def dump(db):
            return [db.execute("SELECT %s FROM %s ORDER BY rowid" % (
                "actor,target,note" if t == "journal" else "*", t)).fetchall() for t in TABLES]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"save.db"
            world.init(path)
            with closing(sqlite3.connect(path)) as disk:
                disk.execute("UPDATE meta SET value='2' WHERE key='seed'")
                disk.commit()
                whole = copy(disk)
        with whole:
            sim.set_auto(whole, True)
        sim.advance(whole, 600)
        with whole:
            happenings.trigger(whole, "festival")
            happenings.trigger(whole, "letter")
        steps = copy(whole)
        sim.advance(whole, 4*1440)
        for minute in range(600, 4*1440, 47):
            sim.advance(steps, minute)
            if minute % 5 == 0:
                steps = copy(steps)
        sim.advance(steps, 4*1440)
        self.assertEqual(dump(whole), dump(steps))


if __name__ == "__main__":
    unittest.main()
