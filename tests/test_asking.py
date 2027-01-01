import unittest

from lab.awareness import START, change, stage
from models import agent
from simulation import activities as sim, social
from simulation.helping import HELP_AGAIN, REFUSED, requests
from simulation.memory import memory_text, recall
from simulation.perception import perspective
from simulation.talking import chat
from tests.test_helping import Plan


class Asking(unittest.TestCase):
    def save(self, compassion=100):
        db = stage("Wizard", health=30, pride=0)
        self.addCleanup(db.close)
        with db:
            change(db, "Knight", location="camp", compassion=compassion)
        return db

    def decide(self, db, model, answer):
        with db:
            mind = Plan("ask:tend", answer+":ask:tend", act="ask:tend@Knight") if model else None
            db.execute("UPDATE meta SET value='1' WHERE key='autonomous'")
            sim.choose_next(db, "Wizard", mind)
            db.execute("UPDATE meta SET value='0' WHERE key='autonomous'")

    def test_accept(self):
        for model in (True, False):
            with self.subTest(model=model):
                db = self.save()
                self.decide(db, model, "accept")
                self.assertEqual(list(db.execute("SELECT actor,kind FROM events ORDER BY seq")),
                                 [("Wizard", "tended"), ("Knight", "tend")])
                self.assertFalse(requests(db, "Wizard"))
                sim.advance(db, START+30)
                self.assertEqual(perspective(db, "Wizard").attributes["health"], 40)
                self.assertGreater(perspective(db, "Wizard").relationships["Knight"]["trust"], 50)
                self.assertEqual(perspective(db, "Knight").relationships["Wizard"]["trust"], 50)
                self.assertIn("Knight agreed to help Wizard", " ".join(n for n, in db.execute("SELECT note FROM journal")))
                sim.advance(db, START+30+HELP_AGAIN-1)
                self.assertNotIn("tend", requests(db, "Wizard")["Knight"])
                sim.advance(db, START+30+HELP_AGAIN)
                self.assertEqual(requests(db, "Wizard"), {"Knight": ["tend", "bring", "fetch"]})

    def test_refuse(self):
        for model in (True, False):
            with self.subTest(model=model):
                db = self.save(0)
                self.decide(db, model, "refuse")
                for name, other, phrase, friendship in (
                        ("Wizard", "Knight", "Knight refused to help you.", 48),
                        ("Knight", "Wizard", "You refused to help Wizard.", 50)):
                    memories = " ".join(memory_text(name, e) for e in recall(db, name, START))
                    self.assertIn(phrase, memories)
                    self.assertEqual(perspective(db, name).relationships[other]["friendship"], friendship)
                self.assertLess(perspective(db, "Wizard").warmth["Knight"], 0)
                self.assertEqual(perspective(db, "Knight").warmth.get("Wizard", 0), 0)
                sim.advance(db, START+REFUSED-1)
                self.assertFalse(requests(db, "Wizard"))
                sim.advance(db, START+REFUSED)
                self.assertIn("ask:tend@Knight", agent.options(db, "Wizard"))

    def test_other_direction(self):
        db = self.save()
        with db:
            chat(db, "Knight", "Wizard", Plan("help:tend", "refuse:tend", "end"))
            self.assertIn("ask:tend@Knight", agent.options(db, "Wizard"))
            change(db, "Wizard", fatigue=70)
        sim.advance(db, START+120)
        with db:
            sim.talk(db, "Knight", "Wizard", Plan("talk", "ask:feed", "accept:ask:feed"), "")
        self.assertEqual(list(db.execute("SELECT actor,kind FROM events ORDER BY seq")),
                         [("Knight", "feed"), ("Wizard", "fed")])
        self.assertIn("cook Wizard", agent.meaning("accept:ask:feed", "Wizard", False, {}))

    def test_limits_and_privacy(self):
        db = self.save()
        def choices():
            return agent.options(db, "Wizard"), social.scores(db, perspective(db, "Wizard"))
        before = choices()
        change(db, "Knight", compassion=0, pride=100, energy=10, anger=100)
        db.execute("UPDATE relations SET bond=json_set(bond,'$.trust',0) WHERE source='Knight'")
        self.assertEqual(choices(), before)
        for attrs in (dict(location="library"), dict(location="camp", health=29)):
            change(db, "Knight", **attrs)
            self.assertNotIn("ask:tend@Knight", choices()[0])
            with self.assertRaises(ValueError):
                chat(db, "Wizard", "Knight", Plan(), aid="ask:tend")
        change(db, "Knight", health=40, sleepiness=75)
        sim.start(db, "sleep", "Knight", "camp")
        self.assertFalse(requests(db, "Wizard"))
