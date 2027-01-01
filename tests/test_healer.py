import json
import unittest
from unittest.mock import patch

from actions import healer, market
from characters.speech import context
from lab.awareness import START, change, stage
from models import agent
from simulation import activities as sim, favors, healing, social
from simulation.helping import helpable, requests
from simulation.memory import memory_text, recall
from simulation.perception import perspective
from tests.test_helping import Plan


class Healer(unittest.TestCase):
    def setUp(self):
        self.db = stage("Wizard", coins=20, health=40, pain=50, illness=30)
        self.addCleanup(self.db.close)
        with self.db:
            change(self.db, "Knight", location="camp", coins=20)

    def attrs(self, name="Wizard"):
        return perspective(self.db, name).attributes

    def go(self, kind, result="well"):
        """Ask for it, or go alone, and wait until it is over."""
        with patch.object(healer, "outcome", return_value=result):
            with self.db:
                if kind == healer.KIND:
                    sim.start(self.db, kind, "Wizard")
                else:
                    self.assertTrue(sim.talk(self.db, "Wizard", "Knight", Plan("ask:"+kind, "accept:ask:"+kind), "", "ask:"+kind))
            where = {n: self.attrs(n)["location"] for n in ("Wizard", "Knight")}
            sim.advance(self.db, START+healer.MINUTES)
        return where

    def test_outcomes(self):
        found = [healer.outcome(roll) for roll in range(20)]
        self.assertEqual({name: found.count(name) for name in healer.RESULTS}, dict(well=12, dear=3, little=3, worse=2))

    def test_alone(self):
        self.assertIn("see healer@town", agent.options(self.db, "Wizard"))
        self.assertEqual(self.go(healer.KIND)["Wizard"], "town")
        a = self.attrs()
        self.assertEqual((a["health"], a["pain"], a["illness"], a["coins"], a["location"]), (80, 10, 0, 8, "camp"))
        self.assertIn("You went to the healer in town and it helped a lot", memory_text("Wizard", recall(self.db, "Wizard", START+healer.MINUTES)[0]))
        self.assertIn("went to the healer for 2.5 hours", context(self.db, "Wizard")["Today"][0])

    def test_once_a_day(self):
        self.go(healer.KIND, "little")
        self.assertIn("see healer: the healer already treated you within the last day", agent.impossible(self.db, "Wizard"))
        self.assertNotIn("bring", requests(self.db, "Wizard").get("Knight", []))

    def test_taken_there_or_fetched(self):
        for kind, place in (("bring", "town"), ("fetch", "camp")):
            with self.subTest(kind=kind):
                self.setUp()
                self.assertEqual(self.go(kind), dict(Wizard=place, Knight="town"))
                self.assertEqual([self.attrs(n)["location"] for n in ("Wizard", "Knight")], ["camp", "camp"])
                self.assertEqual((self.attrs()["health"], self.attrs()["coins"], self.attrs("Knight")["coins"]), (80, 8, 20))
                words = " ".join(memory_text("Wizard", e) for e in recall(self.db, "Wizard", START+healer.MINUTES, 6))
                self.assertIn("Knight took you to the healer" if kind == "bring" else "Knight fetched the healer for you", words)
                seen = " ".join(memory_text("Knight", e) for e in recall(self.db, "Knight", START+healer.MINUTES, 6))
                self.assertIn("You saw that Wizard", seen)
                self.assertGreater(self.attrs()["gratitude"], 0)

    def test_helper_pays(self):
        with self.db:
            change(self.db, "Wizard", coins=3)
        self.go("bring", "dear")
        self.assertEqual((self.attrs()["coins"], self.attrs("Knight")["coins"]), (3, 4))
        self.assertEqual(favors.debts(self.db, "Wizard", "Knight")[0]["amount"], 16)
        self.assertIn("You owe Knight 16 coins for the healer.", context(self.db, "Wizard")["Errands and debts"][0])

    def test_nobody_can_pay(self):
        with self.db:
            for name in ("Wizard", "Knight"):
                change(self.db, name, coins=3)
            self.assertNotIn("bring", helpable(self.db, "Knight").get("Wizard", []))
            # They may still ask. The other cannot say yes.
            with self.assertRaises(AssertionError):
                sim.talk(self.db, "Wizard", "Knight", Plan("ask:bring", "accept:ask:bring"), "", "ask:bring")

    def test_worse_never_kills(self):
        with self.db:
            change(self.db, "Wizard", health=12)
        self.go("fetch", "worse")
        self.assertEqual((self.attrs()["health"], self.attrs()["pain"]), (12, 65))

    def test_closed(self):
        with self.db:
            self.db.execute("UPDATE meta SET value=? WHERE key='minute'", (str(START - START%1440 + market.CLOSES*60),))
        self.assertNotIn("see healer@town", agent.options(self.db, "Wizard"))
        self.assertEqual(requests(self.db, "Wizard"), {"Knight": ["tend", "nurse"]})

    def test_only_for_the_hurt_and_sick(self):
        with self.db:
            change(self.db, "Wizard", health=65, pain=0, illness=0)
        self.assertIn("see healer@town", agent.options(self.db, "Wizard"))
        self.assertEqual(helpable(self.db, "Knight"), {"Wizard": ["tend"]})
        with self.db:
            change(self.db, "Wizard", health=100)
        self.assertNotIn("healer", json.dumps([*agent.options(self.db, "Wizard"), *agent.impossible(self.db, "Wizard")]))

    def test_too_sick_alone(self):
        with self.db:
            change(self.db, "Wizard", illness=60)
        self.assertIn("see healer: you are too sick until you recover a little, unless someone takes you there or fetches the healer", agent.impossible(self.db, "Wizard"))
        self.assertIn("ask:bring@Knight", agent.options(self.db, "Wizard"))

    def test_early_end_treats_nobody(self):
        with self.db:
            event = sim.start(self.db, healer.KIND, "Wizard")
            sim.finish(self.db, event, START+60, "stopped early")
        self.assertEqual((self.attrs()["coins"], healing.treated(self.db, "Wizard", START+60)), (20, False))

    def test_words_without_a_model(self):
        for name in social.VOICE:
            for kind in ("bring", "fetch"):
                self.assertIn(kind, social.VOICE[name])
                self.assertIn(kind, social.PLEA[name])

    def test_news(self):
        self.go(healer.KIND, "worse")
        with self.db:
            from simulation.knowledge import share, untold
            item = next(e for e in untold(self.db, "Wizard", "Knight", START+healer.MINUTES) if e.kind == "healed")
            share(self.db, "Wizard", "Knight", item.id, START+healer.MINUTES, "camp")
        self.assertIn("Wizard told you that they went to the healer in town and felt worse afterwards",
                      " ".join(memory_text("Knight", e) for e in recall(self.db, "Knight", START+healer.MINUTES, 6)))


if __name__ == "__main__":
    unittest.main()
