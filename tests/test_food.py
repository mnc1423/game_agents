import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import world
from actions import food
from characters.speech import context
from lab.awareness import START, NAMES, change, stage
from models import agent
from simulation import activities as sim
from simulation.consequences import finish
from simulation.helping import helpable, requests
from simulation.perception import perspective
from simulation.talking import chat
from tests.test_helping import Plan


class Food(unittest.TestCase):
    def setUp(self):
        self.db = stage("Wizard")
        self.addCleanup(self.db.close)
        with self.db:
            for name in NAMES:
                change(self.db, name, location="camp")

    def stock(self, count):
        self.db.execute("UPDATE meta SET value=? WHERE key='food'", (count,))

    def attrs(self, name="Wizard"):
        return perspective(self.db, name).attributes

    def copy(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        self.db.backup(db)
        return db

    def test_hourly(self):
        db = self.db
        with db:
            change(db, "Wizard", sleepiness=75)
            sim.start(db, "sleep", "Wizard")
        sliced = self.copy()
        sim.advance(db, START+18*60)
        for minute in range(1, 18*60+1):
            sim.advance(sliced, START+minute)
            if minute == 240:
                self.assertEqual(perspective(sliced, "Wizard").attributes["hunger"], 10)
                self.assertEqual(perspective(sliced, "Knight").attributes["hunger"], 20)
        self.assertEqual(dict(world.load(db).nodes), dict(world.load(sliced).nodes))
        self.assertEqual((self.attrs()["hunger"], self.attrs("Knight")["hunger"]), (70, 90))
        self.assertLess(self.attrs()["energy"], 100)
        self.assertLess(self.attrs()["mood"], world.DEFAULTS["mood"])
        self.assertEqual(self.attrs()["health"], 100)

    def test_last_meal(self):
        db = self.db
        with db:
            self.stock(1)
            for name in NAMES:
                change(db, name, hunger=60)
            mind = Plan("talk", "talk", "end")
            chat(db, "Wizard", "Knight", mind)
            self.assertFalse(any("invite:eat@camp" in choices for choices in mind.offered))
            sim.start(db, "eat", "Wizard")
            self.assertEqual(food.stock(db), 0)
            with self.assertRaises(ValueError):
                sim.start(db, "eat", "Knight")
        sim.advance(db, START+30)
        self.assertEqual(self.attrs()["hunger"], 10)
        self.assertEqual(self.attrs("Knight")["hunger"], 60)

    def test_agreement_on_stale_count(self):
        db = self.db
        with db:
            self.stock(2)
            for name in ("Wizard", "Knight"):
                change(db, name, hunger=40)
                sim.start(db, "study", name)
            self.stock(1)
            mind = Plan("invite:eat@camp", "accept:eat@camp")
            self.assertFalse(sim.talk(db, "Wizard", "Knight", mind, ""))
            self.assertEqual(food.stock(db), 1)
            self.assertFalse(list(db.execute("SELECT * FROM events WHERE kind='eat'")))
            for name in ("Wizard", "Knight"):
                self.assertEqual(self.attrs(name)["food"], 1)

    def test_shared_meal_and_gathering(self):
        db = self.db
        with db:
            self.stock(2)
            for name in ("Wizard", "Knight"):
                change(db, name, hunger=55)
            mind = Plan("invite:eat@camp", "accept:eat@camp")
            self.assertTrue(sim.talk(db, "Wizard", "Knight", mind, ""))
            self.assertEqual(food.stock(db), 0)
        sim.advance(db, START+120)
        with db:
            mind = Plan("invite:gather@forest", "accept:gather@forest")
            self.assertTrue(sim.talk(db, "Wizard", "Knight", mind, ""))
        sim.advance(db, START+240)
        self.assertEqual(food.stock(db), 6)
        for kind in ("eat", "gather"):
            self.assertEqual(len(list(db.execute("SELECT * FROM observations WHERE kind=?", (kind,)))), 2)

    def test_gather_early_and_cap(self):
        db = self.db
        with db:
            self.stock(17)
            event = sim.start(db, "gather", "Wizard")
            sim.start(db, "gather", "Knight")
        sim.advance(db, START+60)
        with db:
            finish(db, event, START+60, "stopped early")
        self.assertEqual(food.stock(db), 18)
        sim.advance(db, START+120)
        self.assertEqual(food.stock(db), 20)
        self.assertNotIn("gather@forest", agent.options(db, "Knight"))
        self.assertIn("gather@forest", agent.options(db, "Wizard"))

    def test_last_seen_and_empty_arrival(self):
        db = self.db
        with db:
            change(db, "Wizard", hunger=50)
            self.stock(1)
            sim.start(db, "study", "Wizard")
            self.stock(0)
        sim.advance(db, START+120)
        self.assertIn("food was short", str(context(db, "Wizard")))
        self.assertIn("eat@camp", agent.options(db, "Wizard"))
        with db:
            self.assertIsNone(sim.start(db, "eat", "Wizard"))
        self.assertEqual(self.attrs()["food"], 0)
        self.assertIsNone(sim.current(db, "Wizard"))
        self.assertNotIn("eat@camp", agent.options(db, "Wizard"))
        self.assertIn("gather@forest", agent.options(db, "Wizard"))

    def test_visible_threshold_hides_exact_hunger(self):
        db = self.db
        with db:
            change(db, "Knight", hunger=59)
            self.assertNotIn("feed@Knight", agent.options(db, "Wizard"))
            change(db, "Knight", hunger=60)
            before = agent.options(db, "Wizard"), context(db, "Wizard")
            self.assertIn("feed@Knight", before[0])
            change(db, "Knight", hunger=100)
            self.assertEqual(before, (agent.options(db, "Wizard"), context(db, "Wizard")))

    def test_no_cooking_for_someone_eating(self):
        with self.db as db:
            change(db, "Knight", hunger=80, health=40)
            self.assertEqual(helpable(db, "Wizard")["Knight"], ["tend", "feed", "bring", "fetch"])
            sim.start(db, "eat", "Knight")
            self.assertEqual(helpable(db, "Wizard")["Knight"], ["tend", "bring", "fetch"])

    def test_cooking(self):
        db = self.db
        with db:
            change(db, "Knight", hunger=60)
            self.stock(0)
            self.assertFalse(helpable(db, "Wizard"))
            self.assertFalse(requests(db, "Knight"))
            self.stock(1)
            self.assertIn("hungry", str(context(db, "Wizard")))
            self.assertTrue(sim.talk(db, "Wizard", "Knight", Plan("help:feed", "accept:feed"), "", "feed"))
            self.assertEqual(food.stock(db), 0)
        sim.advance(db, START+30)
        self.assertEqual(self.attrs("Knight")["hunger"], 0)
        with db:
            self.stock(1)
            for name in ("Cleric", "Ranger"):
                change(db, name, location="library", hunger=60)
            self.assertFalse(helpable(db, "Cleric"))
            self.assertFalse(requests(db, "Cleric"))

    def test_migration_and_reset(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        path = Path(folder) / "old.db"
        world.init(path)
        db = sqlite3.connect(path)
        self.addCleanup(db.close)
        with db:
            db.execute("DELETE FROM meta WHERE key='food'")
            db.execute("UPDATE characters SET profile=json_remove(profile,'$.hunger')")
        world.init(path)
        self.assertEqual(food.stock(db), 6)
        sim.advance(db, 60)
        self.assertEqual(perspective(db, "Wizard").attributes["hunger"], 5)
        with db:
            food.take(db)
        world.init(path)
        self.assertEqual(food.stock(db), 5)
        world.new_game(path)
        self.assertEqual(food.stock(db), 6)

    def test_model_and_fallback(self):
        db = self.db
        with db, patch.object(agent, "request") as request:
            change(db, "Wizard", hunger=90)
            request.return_value = dict(choice="eat@camp", thought="Hungry", say="Lunch.")
            mind = agent.Mind("local", "")
            sim.choose_next(db, "Wizard", mind)
            self.assertEqual(sim.current(db, "Wizard").kind, "eat")
            self.stock(0)
            change(db, "Knight", hunger=100, coins=0)
            request.side_effect = OSError
            sim.choose_next(db, "Knight", mind)
            self.assertTrue(mind.failed)
            self.assertEqual(sim.current(db, "Knight").kind, "gather")

    def test_recovery_and_restart(self):
        db = self.db
        with db:
            for name in NAMES:
                change(db, name, hunger=100, energy=0)
            self.stock(0)
            sim.set_auto(db, True)
        sim.advance(db, START+5*60)
        restarted = self.copy()
        for connection in (db, restarted):
            sim.advance(connection, START+12*60)
        for name in NAMES:
            self.assertLess(self.attrs(name)["hunger"], 100)
            self.assertEqual(self.attrs(name)["health"], 100)
        for table in ("characters", "events", "observations", "meta", "relations", "journal"):
            fields = "actor,target,note" if table == "journal" else "*"
            query = f"SELECT {fields} FROM {table} ORDER BY rowid"
            self.assertEqual(list(db.execute(query)), list(restarted.execute(query)))

    def test_week(self):
        db = self.db
        with db:
            sim.set_auto(db, True)
        streak = dict.fromkeys(NAMES, 0)
        hunger, eaters, gatherers = [], set(), set()
        for hour in range(1, 7*24+1):
            for event in sim.advance(db, START+hour*60):
                if event.kind in ("eat", "dine"):
                    eaters.add(event.actor)
                elif event.kind == "gather":
                    gatherers.add(event.actor)
            self.assertTrue(0 <= food.stock(db) <= 20)
            for name, raw in db.execute("SELECT name,profile FROM characters"):
                value = json.loads(raw)["hunger"]
                hunger.append(value)
                streak[name] = streak[name]+1 if value == 100 else 0
                self.assertLessEqual(streak[name], 6)
        self.assertLess(sum(hunger)/len(hunger), 60)
        self.assertEqual(eaters, set(NAMES))
        self.assertGreaterEqual(len(gatherers), 2)
