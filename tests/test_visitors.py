import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

import world
from actions import visiting
from characters.speech import context
from lab.awareness import NAMES, START, change, stage
from models import agent
from simulation import activities as sim, happenings, visitors
from simulation.knowledge import news, share
from simulation.perception import perspective
from tests.test_helping import TABLES, Plan

PLAN = "repair bridge@river"


class Visitors(unittest.TestCase):
    def setUp(self):
        self.db = stage("Wizard", coins=24)
        self.addCleanup(self.db.close)
        self.change("Wizard", location="inn")

    def change(self, name, **values):
        with self.db:
            change(self.db, name, **values)

    def trigger(self, kind):
        with self.db:
            happenings.trigger(self.db, kind)

    def attrs(self, name="Wizard"):
        return perspective(self.db, name).attributes

    def situation(self, name="Wizard"):
        return " ".join(context(self.db, name)["Situation"])

    def agree(self):
        with self.db:
            return sim.talk(self.db, "Wizard", "Knight", Plan("invite:"+PLAN, "accept:"+PLAN), "")

    def test_only_the_inn_knows(self):
        self.change("Knight", location="camp")
        self.trigger("visitor")
        self.assertIn("A traveler is staying at the inn for 48 more hours.", self.situation())
        self.assertIn("meet traveler@inn", agent.options(self.db, "Wizard"))
        self.assertNotIn("traveler", self.situation("Knight"))
        self.assertNotIn("meet traveler@inn", agent.options(self.db, "Knight"))
        with self.assertRaises(ValueError):
            self.trigger("visitor")
        self.change("Knight", location="inn")
        with self.db:
            share(self.db, "Wizard", "Knight", next(iter(news(self.db, "Wizard", "Knight", START))), START, "inn")
        self.assertIn("meet traveler@inn", agent.options(self.db, "Knight"))
        sim.advance(self.db, START+visiting.STAYS)
        self.assertNotIn("traveler", self.situation())
        self.assertFalse(visitors.get(self.db, "traveler"))

    def test_stories_spread(self):
        self.trigger("visitor")
        with self.db:
            sim.start(self.db, visiting.MEET, "Wizard")
        sim.advance(self.db, START+30)
        self.assertNotIn("meet traveler@inn", agent.options(self.db, "Wizard"))
        self.change("Knight", location="inn")
        with self.db:
            for key in news(self.db, "Wizard", "Knight", START+30, 9):
                share(self.db, "Wizard", "Knight", key, START+30, "inn")
        self.assertIn("Wizard told you that a traveler said that", " ".join(context(self.db, "Knight")["Memories"]))
        # Hearing the story is not meeting the traveler, but meeting them once is enough.
        self.assertIn("meet traveler@inn", agent.options(self.db, "Knight"))
        with self.db:
            sim.start(self.db, visiting.MEET, "Knight")
        sim.advance(self.db, START+90)
        self.assertNotIn("meet traveler@inn", agent.options(self.db, "Knight"))

    def test_the_trinket(self):
        self.change("Knight", location="inn", coins=24)
        self.trigger("visitor")
        with self.db:
            sim.start(self.db, visiting.TRINKET, "Wizard")
        sim.advance(self.db, START+10)
        self.assertEqual((self.attrs()["coins"], self.attrs()["trinkets"]), (12, 1))
        with self.db:  # Knight has not noticed that it is gone.
            self.assertIsNone(sim.start(self.db, visiting.TRINKET, "Knight"))
        self.assertEqual(self.attrs("Knight")["coins"], 24)
        self.assertIn("gift@Knight", agent.options(self.db, "Wizard"))
        before = perspective(self.db, "Knight").relationships["Wizard"]["friendship"]
        with self.db:
            sim.carry_out(self.db, perspective(self.db, "Wizard"), dict(choice="gift@Knight", kind="gift", place="inn", thought="", say=""))
        self.assertEqual(self.attrs()["trinkets"], 0)
        self.assertGreater(perspective(self.db, "Knight").relationships["Wizard"]["friendship"], before)
        self.assertIn("Wizard gave you a trinket just now.", context(self.db, "Knight")["Memories"])
        self.assertGreater(perspective(self.db, "Knight").warmth["Wizard"], 0)

    def test_the_job_takes_two(self):
        self.change("Knight", location="inn")
        self.trigger("job")
        self.assertFalse([k for k in agent.options(self.db, "Wizard") if "bridge" in k])
        with self.assertRaises(ValueError), self.db:
            sim.start(self.db, visiting.JOB, "Wizard", "river")
        self.assertTrue(self.agree())
        self.assertIn("agreed to repair the bridge together at the river", " ".join(n for n, in self.db.execute("SELECT note FROM journal")))
        sim.advance(self.db, START+240)
        self.assertEqual([self.attrs(n)["coins"] for n in ("Wizard", "Knight")], [44, 44])
        self.assertEqual(self.attrs()["location"], "camp")
        self.assertFalse(visitors.get(self.db, "job"))
        self.assertNotIn("job", self.attrs())
        self.assertIn("You repaired the bridge with Knight just now.", context(self.db, "Wizard")["Memories"])

    def test_the_model_reads_whole_sentences(self):
        a = self.attrs()
        for verb in ("invite", "accept", "later", "refuse"):
            self.assertIn("repair the bridge together", agent.meaning(f"{verb}:{PLAN}", "Knight", True, {}, a))

    def test_being_asked_is_enough(self):
        self.trigger("job")
        self.change("Knight", location="inn")
        self.assertNotIn("job", self.attrs("Knight"))
        self.assertTrue(self.agree())
        self.assertIn("job", self.attrs("Knight"))

    def test_leaving_early_costs_the_other_the_pay(self):
        self.change("Knight", location="inn")
        self.trigger("job")
        self.agree()
        sim.advance(self.db, START+60)
        with self.db:
            sim.finish(self.db, sim.current(self.db, "Knight"), START+60, "left")
        sim.advance(self.db, START+240)
        self.assertEqual(self.attrs()["coins"], 24)
        self.assertIn("Knight left the bridge job early and cost you the pay", " ".join(context(self.db, "Wizard")["Memories"]))
        self.assertLess(perspective(self.db, "Wizard").warmth["Knight"], 0)
        self.assertTrue(visitors.get(self.db, "job"))

    def test_someone_was_faster(self):
        for name in ("Knight", "Cleric", "Ranger"):
            self.change(name, location="inn")
        self.trigger("job")
        with self.db:
            self.assertTrue(sim.talk(self.db, "Cleric", "Ranger", Plan("invite:"+PLAN, "accept:"+PLAN), ""))
        self.assertFalse(self.agree())
        self.assertNotIn("job", self.attrs())
        self.assertNotIn("job", self.attrs("Knight"))

    def test_never_getting_around_to_it(self):
        self.change("Knight", location="inn")
        self.trigger("job")
        sim.advance(self.db, START+visiting.OPEN-60)
        for name in ("Wizard", "Knight"):
            self.change(name, fatigue=10, energy=90, hunger=10, health=100)
        with self.db:
            sim.talk(self.db, "Wizard", "Knight", Plan("invite:"+PLAN, "later:"+PLAN, "end"), "")
        sim.advance(self.db, START+visiting.OPEN)
        for name in ("Wizard", "Knight"):
            self.assertTrue(self.db.execute("SELECT 1 FROM observations WHERE observer=? AND kind='letdown'", (name,)).fetchone())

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
                disk.execute("UPDATE meta SET value='4' WHERE key='seed'")
                disk.commit()
                whole = copy(disk)
        with whole:
            sim.set_auto(whole, True)
        sim.advance(whole, 600)
        with whole:
            happenings.trigger(whole, "visitor")
            happenings.trigger(whole, "job")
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
