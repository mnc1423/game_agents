import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

import mindmap
import world
from actions import food, market, money
from characters.speech import context
from lab.awareness import NAMES, START, change, stage
from models import agent
from simulation import activities as sim, happenings, social
from simulation.knowledge import news, share
from simulation.memory import recall
from simulation.perception import perspective
from tests.test_helping import Plan

FOOD, BANDAGES = market.FOOD, market.BANDAGES


class Town(unittest.TestCase):
    def setUp(self):
        self.db = stage("Wizard", coins=20)
        self.addCleanup(self.db.close)

    def change(self, name, **values):
        with self.db:
            change(self.db, name, **values)

    def attrs(self, name="Wizard"):
        return perspective(self.db, name).attributes

    def go(self, kind=FOOD, *names):
        with self.db:
            return [sim.start(self.db, kind, name) for name in names or ("Wizard",)]

    def left(self, minute=START):
        return market.stock(self.db, minute)

    def blocked(self, kind=FOOD, name="Wizard"):
        return market.blocked(perspective(self.db, name), kind)

    def test_buying_food_for_camp(self):
        stores = food.stock(self.db)
        self.go()
        self.assertEqual((self.attrs()["location"], self.attrs()["coins"], food.stock(self.db)), ("town", 20, stores))
        self.assertIn("You are in town.", context(self.db, "Wizard")["Situation"][0])
        sim.advance(self.db, START+90)
        a = self.attrs()
        self.assertEqual((a["location"], a["coins"], a["fatigue"], a["food"]), ("camp", 10, 8, stores+5))
        self.assertEqual(self.left()[FOOD], 3)
        self.assertIn("Wizard went to the market for food · fatigue +8, energy -8, camp food +5, coins -10",
                      self.db.execute("SELECT note FROM journal ORDER BY id").fetchone()[0])
        self.assertIn("went to town to buy food for 1.5 hours", context(self.db, "Wizard")["Today"][0])

    def test_only_what_they_can_pay_for_and_store(self):
        self.change("Wizard", coins=5)
        self.go()
        sim.advance(self.db, START+90)
        self.assertEqual((self.attrs()["coins"], self.left()[FOOD]), (1, 6))
        self.assertIn("costs 2 coins and you have 1", self.blocked())
        with self.db:
            change(self.db, "Wizard", coins=20)
            self.db.execute("UPDATE meta SET value='18' WHERE key='food'")
        self.go()
        sim.advance(self.db, START+180)
        self.assertEqual((self.attrs()["coins"], food.stock(self.db)), (16, food.CAPACITY))
        self.assertIn("stores are full", self.blocked())

    def test_leaving_early_buys_nothing(self):
        event, = self.go(BANDAGES)
        with self.db:
            sim.finish(self.db, event, START+60, "left")
        a = self.attrs()
        self.assertEqual((a["coins"], a["bandages"], self.left()), (20, 0, market.STOCK))

    def test_shared_stock_and_who_knows(self):
        for name in ("Knight", "Cleric"):
            self.change(name, location="camp", coins=20)
        self.go(FOOD, "Wizard", "Knight")
        sim.advance(self.db, START+90)
        # Five for one and the last three for the other.
        self.assertEqual((self.attrs("Wizard")["coins"], self.attrs("Knight")["coins"], self.left()[FOOD]), (10, 14, 0))
        self.assertIn("sold out of food", self.blocked(name="Knight"))
        self.assertIsNone(self.blocked(name="Cleric"))
        # Someone who has not heard walks there for nothing, and then knows.
        self.go(FOOD, "Cleric")
        sim.advance(self.db, START+180)
        self.assertEqual(self.attrs("Cleric")["coins"], 20)
        self.assertIn("sold out", self.blocked(name="Cleric"))
        self.assertTrue(self.db.execute("SELECT 1 FROM journal WHERE note LIKE '%Cleric%bought nothing%'").fetchone())

    def test_word_spreads_and_expires(self):
        self.change("Knight", location="camp", coins=20)
        with self.db:
            self.db.execute("INSERT INTO meta VALUES ('market',?)", (json.dumps(dict(day=market.day(START), left={FOOD: 1, BANDAGES: 2, market.MEDICINE: 2})),))
        self.go()
        sim.advance(self.db, START+90)
        (key, text), = news(self.db, "Wizard", "Knight", START+90).items()
        self.assertEqual(text, "You saw that the market had sold out of food just now.")
        self.assertEqual(recall(self.db, "Wizard", START+90), [])
        self.assertIsNone(self.blocked(name="Knight"))
        with self.db:
            share(self.db, "Wizard", "Knight", key, START+90, "camp")
        self.assertIn("sold out", self.blocked(name="Knight"))
        self.assertIsNone(self.blocked(BANDAGES, "Knight"))
        self.assertIn("The market had sold out of food", [row["text"] for row in mindmap.everything(self.db)["news"]])
        opening = (START//1440+1)*1440 + 6*60
        sim.advance(self.db, opening)
        self.assertEqual(self.left(opening), market.STOCK)
        self.assertIsNone(self.blocked(name="Knight"))
        self.assertEqual(news(self.db, "Wizard", "Cleric", opening), {})

    def test_hours_and_storms(self):
        for hour, is_open in ((5, False), (6, True), (17, True), (18, False)):
            with self.db:
                self.db.execute("UPDATE meta SET value=? WHERE key='minute'", (str(3*1440+hour*60),))
            self.assertEqual(self.blocked() is None, is_open, hour)
        self.setUp()
        self.go()
        with self.db:
            happenings.trigger(self.db, "storm")
        self.assertTrue(self.attrs()["clouds"])
        sim.advance(self.db, START+100)
        self.go()
        sim.advance(self.db, START+120)
        a = self.attrs()
        self.assertEqual((a["location"], a["coins"]), ("camp", 10))
        self.assertEqual(self.blocked(), "the storm has closed the road to town")
        self.assertNotIn(FOOD+"@town", agent.options(self.db, "Wizard"))
        self.assertIn("buy food: the storm has closed the road to town", agent.impossible(self.db, "Wizard"))

    def test_bandages(self):
        healed = []
        for rolls in (0, 1):
            db = stage("Cleric", bandages=rolls)
            self.addCleanup(db.close)
            with db:
                change(db, "Knight", location="camp", health=40, pain=60)
            carrying = context(db, "Cleric")["Carrying"]
            self.assertEqual(bool(carrying), bool(rolls))
            self.assertNotIn("bandages", json.dumps(context(db, "Knight")))
            with db:
                self.assertTrue(sim.talk(db, "Cleric", "Knight", Plan("help:tend", "accept:tend"), "", "tend"))
            sim.advance(db, START+30)
            a = perspective(db, "Knight").attributes
            healed.append((a["health"], a["pain"]))
            self.assertEqual(perspective(db, "Cleric").attributes["bandages"], 0)
        self.assertEqual(healed, [(50, 45), (65, 30)])

    def test_carrying_limit(self):
        self.change("Wizard", bandages=2)
        self.go(BANDAGES)
        sim.advance(self.db, START+90)
        self.assertEqual((self.attrs()["bandages"], self.attrs()["coins"]), (3, 15))
        self.assertIn("cannot carry", self.blocked(BANDAGES))
        self.assertFalse([w for w in agent.impossible(self.db, "Wizard") if w.startswith(BANDAGES)])

    def test_going_together(self):
        self.change("Knight", location="camp", coins=20)
        plan = FOOD+"@town"
        with self.db:
            self.assertTrue(sim.talk(self.db, "Wizard", "Knight", Plan("invite:"+plan, "accept:"+plan), ""))
        self.assertIn("agreed to buy food together in town", self.db.execute("SELECT note FROM journal WHERE note LIKE '%agreed%'").fetchone()[0])
        sim.advance(self.db, START+90)
        self.assertIn("You went to market for food with Knight just now.",
                      context(self.db, "Wizard")["Memories"])

    def test_scores_care_about_the_hurt(self):
        self.change("Wizard", coins=24)
        def appeal():
            return next(s.total for s in sim.options_for(self.db, perspective(self.db, "Wizard")) if s.kind == BANDAGES)
        before = appeal()
        self.change("Knight", health=40)
        self.assertEqual(appeal(), before)  # Out of sight.
        self.change("Knight", location="camp")
        self.assertGreater(appeal(), before)

    def test_words(self):
        self.assertEqual(social.pick(perspective(self.db, "Wizard"), "drop:buy food@Knight")["thought"],
                         "I don't feel like buying food with Knight any more.")

    def test_old_save(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"old.db"
            world.init(path)
            with closing(sqlite3.connect(path)) as db, db:
                db.execute("UPDATE characters SET profile=json_remove(profile,'$.bandages')")
            world.init(path)
            with closing(sqlite3.connect(path)) as db:
                state = sim.overview(db)
        self.assertEqual({c["bandages"] for c in state["characters"]}, {0})
        self.assertEqual(state["market"], dict(food=8, bandages=2, medicine=2, potions=2))


if __name__ == "__main__":
    unittest.main()
