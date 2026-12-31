"""Someone who wronged a companion can give them coins, even coins they need themselves."""
import unittest

import world
from lab.awareness import START, change, stage
from models import agent
from simulation import activities as sim, apologies, social
from simulation.helping import profile
from simulation.memory import DAY
from simulation.perception import perspective
from simulation.talking import chat
from characters.speech import context
from tests.test_helping import Plan

A, B = "Cleric", "Knight"
ATONE = "atone@Knight"
WEIGHS = "What you did to Knight still weighs on you."


class Guilt(unittest.TestCase):
    def save(self, name=A, wronged=True, **attrs):
        db = stage(name, **attrs)
        self.addCleanup(db.close)
        with db:
            change(db, B, location="camp")
        if wronged:
            world.apply_change(db, world.load(db), dict(kind="betrayed", actor=B, target=name, values={}))
        return db

    def at(self, db, elapsed):
        with db:
            db.execute("UPDATE meta SET value=? WHERE key='minute'", (START+elapsed,))

    def options(self, db, name=A):
        return agent.options(db, name)

    def notes(self, db, name=A):
        return " ".join(context(db, name)["Memories"])

    def give(self, db, name=A):
        view = perspective(db, name)
        with db:
            sim.social_action(db, view, dict(kind="atone", choice=ATONE, thought="I owe it."), None)

    def value(self, db, name=A):
        return next((s.total for s in social.scores(db, perspective(db, name)) if s.kind == ATONE), None)

    def test_only_after_a_wrong(self):
        db = self.save(wronged=False)
        self.assertNotIn(ATONE, self.options(db))
        self.assertNotIn(WEIGHS, self.notes(db))
        db = self.save()
        self.assertIn(ATONE, self.options(db))
        self.assertIn(WEIGHS, self.notes(db))
        # The one who was hurt has nothing to make up for.
        self.assertNotIn("atone@"+A, self.options(db, B))

    def test_last_coins_with_plain_facts(self):
        text = self.options(self.save(coins=4, hunger=90))[ATONE][0]
        self.assertIn("You would have 0 left", text)
        self.assertIn("A meal at the inn costs 4", text)
        self.assertNotIn(ATONE, self.options(self.save(coins=3)))

    def test_gives_once_a_day_and_counts_as_amends(self):
        db = self.save(coins=20)
        before, had = self.value(db), profile(db, B)["coins"]
        self.give(db)
        self.assertEqual((profile(db, A)["coins"], profile(db, B)["coins"]), (16, had+4))
        self.assertNotIn(ATONE, self.options(db))
        item, = apologies.incidents(db, A, B, START)
        self.assertEqual([what for _, what in item.amends], ["gave coins to"])
        self.assertIn("You gave coins to Knight just now.", self.notes(db))
        with self.assertRaises(ValueError):
            self.give(db)
        self.at(db, DAY)
        self.assertIn(ATONE, self.options(db))
        self.assertLess(self.value(db), before)

    def test_ends_when_forgiven(self):
        db = self.save()
        chat(db, A, B, Plan("apologize", "accept:apology"), apologize=True)
        self.assertNotIn(ATONE, self.options(db))
        self.assertNotIn(WEIGHS, self.notes(db))

    def test_refused_apology_can_be_tried_again(self):
        db = self.save()
        chat(db, A, B, Plan("apologize", "refuse:apology"), apologize=True)
        self.at(db, DAY)
        self.assertIsNone(apologies.available(db, A, B, START+DAY))
        self.give(db)
        self.assertTrue(apologies.available(db, A, B, START+DAY))

    def test_fades_and_depends_on_character(self):
        db = self.save()
        items = apologies.incidents(db, A, B, START)
        kind = dict(duty=80, compassion=80, pride=10)
        weights = [apologies.guilt(kind, items, START+days*DAY) for days in range(6)]
        self.assertEqual(weights, sorted(weights, reverse=True))
        self.assertEqual(weights[-1], 0)
        self.assertGreater(weights[0], apologies.guilt(dict(duty=20, compassion=20, pride=90), items, START))


if __name__ == "__main__":
    unittest.main()
