import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import world
from actions import market, sickness
from characters.speech import context
from lab.awareness import NAMES, START, change, stage
from models import agent
from simulation import activities as sim, happenings, reviews, social
from simulation.helping import helpable, requests
from simulation.perception import perspective
from tests.test_helping import TABLES, Plan


class Sickness(unittest.TestCase):
    def setUp(self):
        self.db = stage("Wizard", coins=20)
        self.addCleanup(self.db.close)

    def change(self, name, **values):
        with self.db:
            change(self.db, name, **values)

    def attrs(self, name="Wizard"):
        return perspective(self.db, name).attributes

    def trigger(self, who=None):
        with self.db, patch.object(happenings, "roll", return_value=NAMES.index(who) if who else 1):
            happenings.trigger(self.db, "sickness")

    def test_onset_and_immunity(self):
        self.trigger("Knight")
        self.assertEqual([self.attrs(n)["illness"] for n in NAMES], [0, 60, 0, 0])
        self.assertTrue(self.db.execute("SELECT 1 FROM journal WHERE note LIKE '%Knight fell ill.'").fetchone())
        with self.assertRaises(ValueError):
            self.trigger("Wizard")
        self.change("Knight", illness=1)
        with self.db:
            sim.start(self.db, "rest", "Knight", "inn")
        sim.advance(self.db, START+60)
        self.assertEqual(self.attrs("Knight")["illness"], 0)
        self.assertTrue(happenings.immune(self.db, "Knight", START+60))
        self.assertFalse(happenings.immune(self.db, "Knight", START+60+sickness.IMMUNE_MINUTES))
        self.trigger("Knight")  # Someone else falls ill instead.
        self.assertEqual(self.attrs("Knight")["illness"], 0)
        self.assertTrue(happenings.anyone_sick(self.db))

    def test_everyone_immune(self):
        with self.db:
            for name in NAMES:
                happenings.recover(self.db, name, START)
        with self.assertRaises(ValueError):
            self.trigger()

    def test_course(self):
        def after(hours, asleep=False, resting=False, ill=60):
            node = dict(illness=ill, energy=100, mood=50)
            for _ in range(hours):
                sickness.hourly(node, asleep, resting)
            return node
        self.assertEqual(after(8), dict(illness=60, energy=84, mood=34))
        self.assertEqual(after(8, asleep=True)["illness"], 28)
        self.assertEqual(after(8, resting=True)["illness"], 36)
        self.assertEqual(after(3, ill=20), dict(illness=20, energy=100, mood=50))

    def test_too_weak(self):
        self.change("Wizard", illness=60, sleepiness=0)
        offered = agent.options(self.db, "Wizard")
        self.assertEqual({k for k in offered if "@" in k},
                         {"rest@camp", "rest@inn", "sleep@camp", "sleep@inn", "study@library", "play dice@inn", "make music@camp"})
        missing = agent.impossible(self.db, "Wizard")
        self.assertIn("train: you are too sick until you recover a little", missing)
        self.assertIn("buy medicine: you are too sick until you recover a little", missing)
        words = " ".join(context(self.db, "Wizard")["Situation"])
        self.assertIn("too weak to train", words)
        self.assertIn("can spread", words)
        self.assertIn("sick", context(self.db, "Wizard")["Body"])
        self.change("Wizard", illness=40)
        self.assertIn("buy medicine@town", agent.options(self.db, "Wizard"))

    def test_only_seen_nearby(self):
        self.change("Knight", illness=60)
        self.assertNotIn("sick", json.dumps(context(self.db, "Wizard")))
        self.change("Knight", location="camp")
        self.assertIn("Knight is here with you, and looks very sick.", context(self.db, "Wizard")["Situation"])
        self.assertEqual(helpable(self.db, "Wizard"), {"Knight": ["nurse", "bring", "fetch"]})
        self.change("Knight", illness=20)  # Too slight to show.
        self.assertEqual(helpable(self.db, "Wizard"), {})

    def test_care_and_medicine(self):
        left = []
        for doses in (0, 1):
            db = stage("Cleric", medicine=doses)
            self.addCleanup(db.close)
            with db:
                change(db, "Knight", location="camp", illness=60)
                self.assertTrue(sim.talk(db, "Cleric", "Knight", Plan("help:nurse", "accept:nurse"), "", "nurse"))
            sim.advance(db, START+30)
            left.append(perspective(db, "Knight").attributes["illness"])
            self.assertEqual(perspective(db, "Cleric").attributes["medicine"], 0)
            self.assertTrue(db.execute("SELECT 1 FROM observations WHERE observer='Knight' AND kind='aided'").fetchone())
        self.assertEqual(left, [50, 25])

    def test_own_medicine(self):
        self.change("Wizard", illness=60, medicine=1)
        self.assertIn("take medicine@camp", agent.options(self.db, "Wizard"))
        with self.db:
            sim.start(self.db, "take medicine", "Wizard")
        self.assertEqual(self.attrs()["medicine"], 0)
        sim.advance(self.db, START+30)
        self.assertEqual(self.attrs()["illness"], 35)
        with self.assertRaises(ValueError), self.db:
            sim.start(self.db, "take medicine", "Wizard")

    def test_buying_medicine(self):
        with self.db:
            sim.start(self.db, market.MEDICINE, "Wizard")
        sim.advance(self.db, START+90)
        self.assertEqual((self.attrs()["medicine"], self.attrs()["coins"], self.attrs()["location"]), (1, 14, "camp"))
        self.assertIn("You have 1 dose of medicine", context(self.db, "Wizard")["Carrying"][0])

    def test_asking(self):
        self.change("Knight", location="camp")
        self.change("Wizard", illness=60)
        self.assertEqual(requests(self.db, "Wizard"), {"Knight": ["nurse", "bring", "fetch"]})
        with self.db:
            self.assertTrue(sim.talk(self.db, "Wizard", "Knight", Plan("ask:nurse", "accept:ask:nurse"), "", "ask:nurse"))
        self.assertEqual({k for k, in self.db.execute("SELECT kind FROM events WHERE done=0")}, {"nurse", "nursed"})

    def test_words_without_a_model(self):
        for name in NAMES:
            self.assertIn("nurse", social.VOICE[name])
            self.assertIn("nurse", social.PLEA[name])

    def test_spreading_needs_the_same_place(self):
        self.change("Knight", location="camp", illness=60)
        self.change("Cleric", location="inn")
        with self.db, patch.object(happenings, "roll", return_value=0):
            happenings.recover(self.db, "Ranger", START)
            change(self.db, "Ranger", location="camp")
            happenings.spread(self.db, START)
        self.assertEqual([self.attrs(n)["illness"] for n in NAMES], [60, 60, 0, 0])
        self.change("Wizard", illness=0)
        self.change("Knight", illness=20)
        with self.db, patch.object(happenings, "roll", return_value=0):
            happenings.spread(self.db, START)
        self.assertEqual(self.attrs()["illness"], 0)

    def test_reconsidering(self):
        self.change("Knight", location="library")
        with self.db:
            self.db.execute("UPDATE meta SET value='1' WHERE key='autonomous'")
            sim.start(self.db, "study", "Wizard")
            sim.start(self.db, "study", "Knight")
        self.trigger("Knight")
        self.assertEqual(reviews.pending_reason(self.db, "Knight")["fact"], "You have fallen ill.")
        self.assertEqual(reviews.pending_reason(self.db, "Wizard")["fact"], "Knight now looks very sick.")

    def save(self, seed, random=False):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"save.db"
            world.init(path)
            with closing(sqlite3.connect(path)) as disk:
                disk.execute("UPDATE meta SET value=? WHERE key='seed'", (seed,))
                disk.commit()
                db = self.copy(disk)
        with db:
            happenings.set_random(db, random)
            sim.set_auto(db, True)
        return db

    def copy(self, db):
        fresh = sqlite3.connect(":memory:")
        self.addCleanup(fresh.close)
        fresh.deserialize(db.serialize())
        return fresh

    def test_same_result_in_small_steps_and_after_restarts(self):
        def dump(db):
            return [db.execute("SELECT %s FROM %s ORDER BY rowid" % (
                "actor,target,note" if t == "journal" else "*", t)).fetchall() for t in TABLES]
        for seed in ("4", "5"):
            whole = self.save(seed)
            sim.advance(whole, 600)
            with whole:
                happenings.trigger(whole, "sickness")
            steps = self.copy(whole)
            sim.advance(whole, 4*1440)
            for minute in range(600, 4*1440, 47):
                sim.advance(steps, minute)
                if minute % 5 == 0:
                    steps = self.copy(steps)
            sim.advance(steps, 4*1440)
            self.assertEqual(dump(whole), dump(steps))
            self.assertFalse(happenings.anyone_sick(whole))

    def test_random_illness(self):
        db = self.save("7", random=True)
        sim.advance(db, 30*1440)
        count, = db.execute("SELECT count(*) FROM journal WHERE note LIKE '%fell ill.'").fetchone()
        self.assertTrue(1 <= count <= 8, count)

    def test_old_save(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"old.db"
            world.init(path)
            with closing(sqlite3.connect(path)) as db, db:
                db.execute("UPDATE characters SET profile=json_remove(profile,'$.illness','$.medicine')")
                # A market saved before it sold medicine.
                db.execute("INSERT INTO meta VALUES ('market',?)", (json.dumps(dict(day=market.day(0), left={market.FOOD: 1})),))
            world.init(path)
            with closing(sqlite3.connect(path)) as db:
                state = sim.overview(db)
        self.assertEqual({(c["illness"], c["medicine"]) for c in state["characters"]}, {(0, 0)})
        self.assertEqual(state["market"], dict(food=1, bandages=2, medicine=2, potions=2))


if __name__ == "__main__":
    unittest.main()
