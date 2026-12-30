import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

import world
from actions import food, market, scarcity
from characters.speech import context
from lab.awareness import NAMES, START, change, stage
from models import agent
from simulation import activities as sim, happenings, shortage, social
from simulation.knowledge import news, share
from simulation.perception import perspective
from tests.test_helping import TABLES, Plan


class Shortage(unittest.TestCase):
    def setUp(self):
        self.db = stage("Wizard", coins=24)
        self.addCleanup(self.db.close)

    def change(self, name, **values):
        with self.db:
            change(self.db, name, **values)

    def stores(self, amount):
        with self.db:
            self.db.execute("UPDATE meta SET value=? WHERE key='food'", (str(amount),))

    def begin(self):
        with self.db:
            happenings.trigger(self.db, "shortage")

    def situation(self, name="Wizard"):
        return " ".join(context(self.db, name)["Situation"])

    def do(self, kind, minutes, name="Wizard"):
        start = perspective(self.db, name).minute
        with self.db:
            sim.start(self.db, kind, name)
        sim.advance(self.db, start+minutes)

    def test_start_and_end(self):
        self.stores(7)
        self.begin()
        self.assertEqual(food.stock(self.db), 3)
        self.assertEqual(market.stock(self.db, START)[market.FOOD], scarcity.STOCK)
        with self.assertRaises(ValueError):
            self.begin()
        self.assertIn("half of the food at camp had spoiled", {f for f, in self.db.execute("SELECT fact FROM observations WHERE observer='Wizard'")})
        self.assertFalse(self.db.execute("SELECT 1 FROM observations WHERE observer='Knight'").fetchone())
        sim.advance(self.db, START+3*1440)
        self.assertFalse(shortage.now(self.db))
        self.assertEqual(market.stock(self.db, START+4*1440)[market.FOOD], market.STOCK[market.FOOD])

    def test_harvest_is_learned_by_gathering(self):
        self.begin()
        self.assertIn("collect 3 portions", agent.options(self.db, "Wizard")["gather@forest"][0])
        self.assertNotIn("little food left", self.situation())
        before = food.stock(self.db)
        self.do("gather", 120)
        self.assertEqual(food.stock(self.db), before+1)
        self.assertIn("The forest has very little food left.", self.situation())
        self.assertIn("collect only 1 portion", agent.options(self.db, "Wizard")["gather@forest"][0])
        self.assertNotIn("little food left", self.situation("Knight"))

    def test_price_is_learned_in_town(self):
        self.begin()
        self.assertIn("at 2 coins each", agent.options(self.db, "Wizard")["buy food@town"][0])
        self.do(market.FOOD, 90)
        self.assertEqual(perspective(self.db, "Wizard").attributes["coins"], 24-4*4)
        with self.db:  # They took the last portions, so pretend it is another day.
            self.db.execute("DELETE FROM observations WHERE kind='soldout'")
        self.assertIn("at 4 coins each", agent.options(self.db, "Wizard")["buy food@town"][0])
        self.change("Wizard", coins=3)
        self.assertIn("buy food: it costs 4 coins and you have 3", agent.impossible(self.db, "Wizard"))

    def test_belief_outlives_the_shortage(self):
        self.begin()
        self.do("gather", 120)
        with self.db:
            self.db.execute("DELETE FROM meta WHERE key='shortage'")
        self.assertIn("scarce", perspective(self.db, "Wizard").attributes)
        self.do("gather", 120)
        self.assertNotIn("scarce", perspective(self.db, "Wizard").attributes)
        self.change("Knight", location="camp")
        texts = " ".join(news(self.db, "Wizard", "Knight", START+240, 9).values())
        self.assertIn("full of food again", texts)
        self.assertNotIn("very little left", texts)

    def test_telling(self):
        self.begin()
        self.do("gather", 120)
        self.change("Knight", location="camp")
        with self.db:
            key = next(k for k, t in news(self.db, "Wizard", "Knight", START+120, 9).items() if "very little left" in t)
            share(self.db, "Wizard", "Knight", key, START+120, "camp")
        self.assertIn("scarce", perspective(self.db, "Knight").attributes)

    def test_agreement(self):
        self.change("Knight", location="camp")
        self.begin()
        self.assertFalse(shortage.can_suggest(self.db, "Wizard", "Knight", START))
        with self.db:
            shortage.learn(self.db, "Wizard", START, "scarce", "forest")
            self.assertTrue(shortage.can_suggest(self.db, "Wizard", "Knight", START))
            self.assertFalse(sim.talk(self.db, "Wizard", "Knight", Plan("talk", "talk", "pact:food", "accept:pact", "end"), ""))
        for name, other in (("Wizard", "Knight"), ("Knight", "Wizard")):
            self.assertIn(f"You and {other} agreed to eat camp food only when very hungry.", self.situation(name))
        self.assertFalse(shortage.can_suggest(self.db, "Wizard", "Knight", START))
        self.change("Wizard", hunger=40)
        self.assertIn("You agreed with Knight not to do this", agent.options(self.db, "Wizard")["eat@camp"][0])
        self.change("Wizard", hunger=65)
        self.assertNotIn("You agreed with Knight", agent.options(self.db, "Wizard")["eat@camp"][0])

    def test_refused_agreement(self):
        self.change("Knight", location="camp")
        with self.db:
            self.db.execute("INSERT INTO meta VALUES ('shortage','{\"since\":0}')")
            shortage.learn(self.db, "Wizard", START, "scarce", "forest")
            sim.talk(self.db, "Wizard", "Knight", Plan("talk", "talk", "pact:food", "refuse:pact", "end"), "")
        self.assertFalse(shortage.pacts(self.db, "Wizard", START))

    def kinds(self, name):
        return {k for k, in self.db.execute("SELECT kind FROM observations WHERE observer=? AND kind IN ('broke','took','brought')", (name,))}

    def test_what_others_remember(self):
        self.change("Knight", location="camp", hunger=55)
        self.change("Cleric", location="camp", hunger=10)
        self.change("Wizard", hunger=40)
        self.stores(6)
        self.begin()
        with self.db:
            shortage.agree(self.db, "Wizard", "Cleric", START, "camp", "deal")
        self.do("eat", 30)
        self.assertEqual({n: self.kinds(n) for n in NAMES}, dict(Wizard={"broke"}, Knight={"took"}, Cleric={"broke"}, Ranger=set()))
        warmth = perspective(self.db, "Cleric").warmth
        self.assertLess(warmth["Wizard"], 0)
        self.do("gather", 120)
        self.assertIn("brought", self.kinds("Knight"))
        self.assertIn("Wizard brought food for you and the camp", " ".join(context(self.db, "Knight")["Memories"]))

    def test_ordinary_meals_leave_no_grudge(self):
        self.change("Knight", location="camp", hunger=90)
        self.change("Wizard", hunger=40)
        self.stores(2)
        self.do("eat", 30)
        self.assertEqual(self.kinds("Knight"), set())

    def test_words_without_a_model(self):
        self.assertEqual({len(social.PACT[n]) for n in NAMES}, {3})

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
            happenings.trigger(whole, "shortage")
        steps = copy(whole)
        sim.advance(whole, 4*1440)
        for minute in range(600, 4*1440, 47):
            sim.advance(steps, minute)
            if minute % 5 == 0:
                steps = copy(steps)
        sim.advance(steps, 4*1440)
        self.assertEqual(dump(whole), dump(steps))
        self.assertLess(max(json.loads(p)["hunger"] for p, in whole.execute("SELECT profile FROM characters")), 100)


if __name__ == "__main__":
    unittest.main()
