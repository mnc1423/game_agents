import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

import world
from actions import food, money
from characters.speech import context
from lab.awareness import NAMES, START, change, stage
from models import agent
from simulation import activities as sim
from simulation import social
from simulation.helping import helpable, requests, seekable
from simulation.memory import memory_text, recall
from simulation.perception import perspective
from tests.test_helping import TABLES, Plan


class Money(unittest.TestCase):
    def setUp(self):
        self.db = stage("Wizard")
        self.addCleanup(self.db.close)
        with self.db:
            for name in NAMES:
                change(self.db, name, coins=money.START)

    def change(self, name, **values):
        with self.db:
            change(self.db, name, **values)

    def coins(self, name="Wizard"):
        return perspective(self.db, name).attributes["coins"]

    def copy(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        self.db.backup(db)
        return db

    def test_shift(self):
        with self.db:
            sim.start(self.db, "work", "Wizard")
        self.assertEqual(self.coins(), money.START)
        sim.advance(self.db, START+120)
        a = perspective(self.db, "Wizard").attributes
        self.assertEqual((a["coins"], a["fatigue"], a["location"]), (18, 12, "inn"))
        self.assertIn("worked at the inn · fatigue +12, energy -12, coins +8", self.db.execute("SELECT note FROM journal").fetchone()[0])
        self.assertIn("You worked at the inn for 2 hours", context(self.db, "Wizard")["Today"][0].replace("So far you", "You"))

    def test_leaving_early_pays_for_the_time(self):
        for minutes, pay in ((14, 0), (15, 1), (60, 4), (119, 7)):
            db = self.copy()
            with db:
                event = sim.start(db, "work", "Wizard")
                sim.finish(db, event, START+minutes, "left")
            self.assertEqual(perspective(db, "Wizard").attributes["coins"], 10+pay)

    def test_buying_a_meal(self):
        stock = food.stock(self.db)
        self.assertNotIn("dine@inn", agent.options(self.db, "Wizard"))
        self.assertNotIn("dine", agent.limits(self.db, "Wizard"))
        self.change("Wizard", hunger=80, coins=5)
        self.assertIn("costs 4 coins", agent.options(self.db, "Wizard")["dine@inn"][0])
        with self.db:
            sim.start(self.db, "dine", "Wizard")
        self.assertEqual(self.coins(), 1)
        sim.advance(self.db, START+30)
        a = perspective(self.db, "Wizard").attributes
        self.assertEqual((a["coins"], a["hunger"], food.stock(self.db)), (1, 30, stock))
        self.assertNotIn("dine@inn", agent.options(self.db, "Wizard"))
        self.assertIn("dine: a meal at the inn costs 4 coins and you have 1", agent.limits(self.db, "Wizard"))
        with self.assertRaises(ValueError), self.db:
            sim.start(self.db, "dine", "Wizard")
        self.assertEqual(self.coins(), 1)

    def test_too_tired_to_work(self):
        self.change("Wizard", fatigue=75)
        self.assertNotIn("work@inn", agent.options(self.db, "Wizard"))
        self.assertIn("work: too tired or hurt to work", agent.limits(self.db, "Wizard"))

    def test_only_the_owner_knows(self):
        self.change("Wizard", coins=3)
        self.change("Knight", coins=77, location="camp")
        layers, notes = agent.notes(self.db, "Wizard")
        self.assertEqual(layers["Coins"], ["You have 3 coins. That is too little for a meal at the inn (4) or a roll of bandages (5) or a dose of medicine (6). A shift at the inn pays 8 coins."])
        self.assertNotIn("77", notes + str(agent.options(self.db, "Wizard")) + agent.limits(self.db, "Wizard"))
        self.change("Wizard", coins=1)
        self.assertIn("You have 1 coin. That is too little for a portion of food in town (2)", context(self.db, "Wizard")["Coins"][0])

    def hungry_pair(self, **knight):
        self.change("Wizard", location="inn")
        self.change("Knight", **(dict(location="inn", hunger=80, coins=0) | knight))

    def test_treat_a_friend(self):
        self.hungry_pair()
        self.assertEqual(helpable(self.db, "Wizard"), {"Knight": ["buy"]})
        self.assertIn("buy Knight a meal here", agent.options(self.db, "Wizard")["buy@Knight"][0])
        with self.db:
            self.assertTrue(sim.talk(self.db, "Wizard", "Knight", Plan("help:buy", "accept:buy"), "", "buy"))
        self.assertEqual((self.coins(), self.coins("Knight")), (6, 0))
        kinds = {k for k, in self.db.execute("SELECT kind FROM events WHERE done=0")}
        self.assertEqual(kinds, {"buy", "bought"})
        self.assertEqual((helpable(self.db, "Wizard"), requests(self.db, "Knight")), ({}, {}))
        sim.advance(self.db, START+30)
        self.assertEqual(perspective(self.db, "Knight").attributes["hunger"], 30)
        self.assertIn("Wizard looked after you just now.", [memory_text("Knight", e) for e in recall(self.db, "Knight", START+30)])
        self.assertIn("ate a meal paid for by Wizard", context(self.db, "Knight")["Today"][0])

    def test_refused_treat_costs_nothing(self):
        self.hungry_pair()
        with self.db:
            self.assertFalse(sim.talk(self.db, "Wizard", "Knight", Plan("help:buy", "refuse:buy", "end"), "", "buy"))
        self.assertEqual(self.coins(), 10)
        self.assertEqual(helpable(self.db, "Wizard"), {})
        self.assertIn("Knight did not want help from you just now.", [memory_text("Wizard", e) for e in recall(self.db, "Wizard", START)])

    def test_cannot_afford_to_treat(self):
        self.hungry_pair()
        self.change("Wizard", coins=3)
        self.assertEqual(helpable(self.db, "Wizard"), {})
        self.assertIn("a meal here costs 4 coins and you have 3", agent.limits(self.db, "Wizard"))

    def test_asking_never_reveals_an_empty_purse(self):
        self.hungry_pair()
        for coins, choices in ((10, ["accept:ask:buy", "refuse:ask:buy"]), (0, ["refuse:ask:buy"])):
            self.change("Wizard", coins=coins)
            self.assertEqual(requests(self.db, "Knight"), {"Wizard": ["buy"]})
        mind = Plan("ask:buy", "refuse:ask:buy")
        with self.db:
            sim.talk(self.db, "Knight", "Wizard", mind, "", "ask:buy")
        self.assertEqual(mind.offered[1], ["refuse:ask:buy"])
        self.change("Knight", coins=4)
        self.assertEqual(requests(self.db, "Knight"), {})

    def test_agreeing_to_treat(self):
        self.hungry_pair()
        with self.db:
            self.assertTrue(sim.talk(self.db, "Knight", "Wizard", Plan("ask:buy", "accept:ask:buy"), "", "ask:buy"))
        self.assertEqual((self.coins(), self.coins("Knight")), (6, 0))

    def test_meals_match_the_place(self):
        self.hungry_pair(location="camp")
        self.change("Wizard", location="camp")
        self.assertEqual(helpable(self.db, "Wizard"), {"Knight": ["feed"]})
        self.hungry_pair(hunger=20, fatigue=85)
        self.assertEqual(helpable(self.db, "Wizard"), {})
        self.assertIn("cooking requires a campfire", agent.limits(self.db, "Wizard"))

    def test_eating_out_together(self):
        self.hungry_pair(coins=4, hunger=50)
        self.change("Wizard", hunger=50)
        with self.db:
            self.assertTrue(sim.talk(self.db, "Wizard", "Knight", Plan("invite:dine@inn", "accept:dine@inn"), ""))
        self.assertEqual((self.coins(), self.coins("Knight")), (6, 0))
        sim.advance(self.db, START+30)
        self.assertIn("You ate at the inn with Knight just now.", [memory_text("Wizard", e) for e in recall(self.db, "Wizard", START+30)])
        self.change("Knight", hunger=50)
        self.change("Wizard", hunger=50)
        sim.advance(self.db, START+200)
        mind = Plan("invite:dine@inn", "refuse:dine@inn", "end")
        with self.db:
            sim.talk(self.db, "Wizard", "Knight", mind, "")
        self.assertNotIn("accept:dine@inn", mind.offered[1])

    def test_look_for_a_hungry_friend(self):
        self.hungry_pair()
        view = perspective(self.db, "Wizard")
        with self.db:
            sim.move(self.db, view, sim.Event("a", START, "look", "Wizard", "inn"))
            sim.move(self.db, view, sim.Event("b", START, "look", "Wizard", "camp"))
            view = perspective(self.db, "Wizard")
            self.assertEqual(list(seekable(self.db, view, {"Knight": "inn"})), [("Knight", "buy", "inn")])
            change(self.db, "Wizard", coins=0)
        self.assertEqual(list(seekable(self.db, perspective(self.db, "Wizard"), {"Knight": "inn"})), [])

    def test_words_without_a_model(self):
        self.assertTrue(all("buy" in words for words in (*social.VOICE.values(), *social.PLEA.values())))
        self.hungry_pair()
        with self.db:
            self.assertIn("buy@Knight", [s.kind for s in social.scores(self.db, perspective(self.db, "Wizard"))])
            sim.talk(self.db, "Wizard", "Knight", social, "", "buy")

    def test_old_save(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "old.db"
            world.init(path)
            with closing(sqlite3.connect(path)) as db, db:
                db.execute("UPDATE characters SET profile=json_remove(profile,'$.coins')")
                db.execute("UPDATE characters SET profile=json_set(profile,'$.coins',3) WHERE name='Knight'")
            world.init(path)
            with closing(sqlite3.connect(path)) as db:
                found = {n: json.loads(p)["coins"] for n, p in db.execute("SELECT name,profile FROM characters")}
        self.assertEqual(found, dict.fromkeys(NAMES, money.START) | {"Knight": 3})

    def test_ten_days(self):
        with self.db:
            for name in NAMES:
                change(self.db, name, location="camp")
            sim.set_auto(self.db, True)
        other = self.copy()
        for hour in range(1, 241):
            sim.advance(self.db, START+hour*60)
            coins = [self.coins(name) for name in NAMES]
            self.assertTrue(0 <= min(coins) and max(coins) < 50, coins)  # One of their goals is to save 40.
        sim.advance(other, START+240*60)
        count = dict(self.db.execute("SELECT kind,count(*) FROM events WHERE done=1 GROUP BY kind"))
        self.assertTrue(8 <= count["work"] <= 60, count)
        self.assertGreater(count["eat"], 10)
        # Fish from the river leaves less need for meals at the inn.
        self.assertGreater(count["dine"], 5)
        for table in TABLES:
            fields = "actor,target,note" if table == "journal" else "*"
            query = f"SELECT {fields} FROM {table} ORDER BY rowid"
            self.assertEqual(list(self.db.execute(query)), list(other.execute(query)), table)


if __name__ == "__main__":
    unittest.main()
