import json
import unittest

from lab.awareness import START, change, stage
from models import agent, why
from motivation.utility import liking
from simulation import activities as sim, companions, social
from simulation.memory import DAY
from simulation.perception import perspective
from tests.test_helping import Plan

A, B, C = "Wizard", "Ranger", "Cleric"
TRAIN = "train@training ground"


class Companions(unittest.TestCase):
    def setUp(self):
        self.db = stage(A)
        self.addCleanup(self.db.close)
        for name in (B, C, "Knight"):
            change(self.db, name, location="camp")

    def past(self, value, other=B, kind="train", actor=A, times=3, last=START):
        known = companions.get(self.db, actor)
        known.setdefault(kind, {})[other] = [times, value, last]
        self.db.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", ("company:"+actor, json.dumps(known)))

    def view(self, name=A):
        return perspective(self.db, name)

    def notes(self, minute=START):
        return companions.described(self.db, A, minute, {"train": "training", "study": "studying"})

    def test_only_what_both_agreed_on_and_finished_counts(self):
        with self.db:
            sim.talk(self.db, A, B, Plan("invite:"+TRAIN, "accept:"+TRAIN), "")
        self.assertEqual(companions.get(self.db, A), {})
        sim.advance(self.db, START+DAY//4)
        for name, other in ((A, B), (B, A)):
            known = companions.get(self.db, name)["train"]
            self.assertEqual((list(known), known[other][0]), ([other], 1))
        self.assertEqual(companions.get(self.db, C), {})
        self.assertNotIn("liking", self.view().attributes)

    def test_what_makes_good_company(self):
        def went(other=B, again=False):
            return companions.went(self.db, A, other, "train", START, again)
        usual = went()
        for attrs in (dict(mood=10), dict(fatigue=95), dict(pride=0, duty=0)):
            with self.subTest(attrs):
                before = {k: self.view(B).attributes[k] for k in attrs}
                change(self.db, B, **attrs)
                self.assertLess(went(), usual)
                change(self.db, B, **before)
        self.assertLess(went(again=True), usual)
        # Affection is something else.
        self.db.execute("UPDATE relations SET bond=json_set(bond,'$.friendship',100)")
        self.assertEqual(went(), usual)

    def test_it_takes_more_than_once_and_fades(self):
        self.past(80, times=1)
        self.assertEqual(self.notes(), [])
        self.past(80, times=2)
        self.assertEqual(self.notes(), ["You like training with Ranger (2 times so far)."])
        self.assertEqual(self.notes(START+companions.LASTS), [])

    def test_a_favorite_stands_out(self):
        self.past(70)
        self.past(68, C)
        self.assertEqual(companions.favorites(self.db, A, START), {})
        self.past(60, C)
        self.assertEqual(companions.favorites(self.db, A, START), {"train": B})
        self.assertIn("more than with anyone else", self.notes()[0])
        self.past(30, C)
        self.assertEqual(self.notes()[1], "You did not enjoy training with Cleric (3 times so far).")
        self.past(50)
        self.assertEqual(companions.favorites(self.db, A, START), {})

    def test_each_activity_and_each_side_on_its_own(self):
        self.past(80)
        self.past(80, C, "study")
        view = self.view()
        self.assertEqual([liking(view, who, kind) for who, kind in ((B, "train"), (C, "study"), (B, "study"), (C, "train"), (B, "sleep"))], [9, 9, 0, 0, 0])
        self.assertEqual(liking(self.view(B), A, "train"), 0)
        self.past(80, kind="eat")
        self.assertEqual(liking(self.view(), B, "dine"), 9)

    def test_it_decides_a_close_invitation(self):
        def yes():
            return sum(social.answer(self.view(), B, ["accept:"+TRAIN, "refuse:"+TRAIN], 0, roll)[0].startswith("accept") for roll in range(17))
        usual = yes()
        self.past(65)
        self.assertGreater(yes(), usual)
        self.past(35)
        self.assertLess(yes(), usual)

    def test_keeping_away_is_stronger(self):
        from dataclasses import replace
        self.past(100)
        view = self.view()
        self.assertEqual(liking(view, B, "train"), 10)
        for wish in ("distance", "unwanted"):
            self.assertEqual(liking(replace(view, attributes=view.attributes | {wish: [B]}), B, "train"), 0)

    def test_a_crowd_adds_nothing(self):
        change(self.db, A, fatigue=40)
        for name in (B, C, "Knight"):
            self.past(80, name, "rest")
        scores = {s.kind: s.parts for s in sim.scores_for(self.db, self.view())}
        self.assertEqual(scores["rest"]["liking"], 9)

    def test_the_model_reads_it_and_the_card_shows_it(self):
        self.past(80)
        text = agent.notes(self.db, A)[1]
        self.assertIn("Company: You like training with Ranger (3 times so far).", text)
        part, = [p for p in why.Asked(text+"Decide.", "What you can do now:\n- wait: wait").parts("") if p["key"] == "liking"]
        self.assertEqual(part["facts"], ["You like training with Ranger (3 times so far)."])
        self.assertEqual({c["name"]: c["favorites"] for c in sim.overview(self.db)["characters"]}[A], {"train": B})
