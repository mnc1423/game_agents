"""Grief takes the appetite and the sleep rhythm, and anger looks for somewhere to go."""
import unittest

from actions import driven, grieving, strain
from characters.speech import context
from lab.awareness import START, change, stage
from models import agent
from simulation import activities as sim, apologies, distance, shouting, social
from simulation.helping import profile
from simulation.memory import warmth
from simulation.perception import perspective

A, B, SEES = "Cleric", "Knight", "Ranger"


class Feelings(unittest.TestCase):
    def save(self, name=A, here=(), **attrs):
        db = stage(name, **attrs)
        self.addCleanup(db.close)
        with db:
            for other in here:
                change(db, other, location="camp")
        return db

    def score(self, db, kind, name=A):
        return max((s.total for s in sim.options_for(db, perspective(db, name)) if s.kind == kind), default=None)

    def do(self, db, kind, name=A):
        with db:
            event = sim.start(db, kind, name)
        sim.advance(db, event.minute)
        return profile(db, name)


class Grief(Feelings):
    def test_no_appetite_until_very_hungry(self):
        calm, sad, starving = self.save(hunger=60), self.save(hunger=60, grief=80), self.save(hunger=75, grief=80)
        self.assertIn("hungry but without appetite", context(sad, A)["Body"])
        for db in (calm, starving):
            self.assertNotIn("appetite", " ".join(context(db, A)["Body"]))
            self.assertNotIn("appetite", agent.options(db, A)["eat@camp"][0])
        # Hunger that they do not feel gives no warnings.
        self.assertIn("every bite would be an effort", agent.options(sad, A)["eat@camp"][0])
        self.assertIn("food has no taste", agent.notes(sad, A)[1])
        self.assertNotIn("your hunger will start", agent.notes(sad, A)[1])
        self.assertIn("Only eating eases your hunger", agent.notes(starving, A)[1])
        self.assertLess(self.score(sad, "eat"), self.score(calm, "eat")-50)
        self.assertGreaterEqual(self.score(starving, "eat"), self.score(self.save(hunger=75), "eat"))
        # They can still eat. It is only harder.
        self.assertIn("eat@camp", agent.options(sad, A))

    def test_stays_in_bed(self):
        for grief, sleepiness, can in ((0, 25, False), (80, 25, True), (80, 10, False), (30, 25, False)):
            options = agent.options(self.save(grief=grief, sleepiness=sleepiness), A)
            self.assertEqual("sleep@camp" in options, can, (grief, sleepiness))
        self.assertIn("You are hardly sleepy", agent.options(self.save(grief=80, sleepiness=25), A)["sleep@camp"][0])

    def test_works_past_the_limit_and_pays_for_it(self):
        self.assertNotIn("work@inn", agent.options(self.save(fatigue=75), A))
        db = self.save(fatigue=75, grief=80, pain=0)
        text = agent.options(db, A)["work@inn"][0]
        self.assertIn("so tired that you would normally have to stop", text)
        self.assertIn("costs you about 4 of your 100 health", text)
        a = self.do(db, "work")
        self.assertEqual((a["health"], a["pain"], a["grief"]), (96, 6, 80-driven.DISTRACTS))
        # Nobody goes on forever.
        for worn in (dict(fatigue=90), dict(fatigue=75, energy=5), dict(fatigue=75, health=20)):
            self.assertNotIn("work@inn", agent.options(self.save(grief=80, **worn), A))

    def test_no_cost_within_the_limit(self):
        for kind, (fatigue, energy) in driven.LIMITS.items():
            self.assertEqual(strain.effects(dict(health=100, fatigue=fatigue-1, energy=energy), kind), {})

    def test_study_distracts_only_those_who_grieve(self):
        text = "Keeps your mind off the bad news"
        self.assertIn(text, agent.options(self.save(grief=grieving.VISIBLE), A)["study@library"][0])
        self.assertNotIn(text, agent.options(self.save(), A)["study@library"][0])


class Anger(Feelings):
    def test_training_lets_it_off_even_when_tired(self):
        self.assertNotIn("train@training ground", agent.options(self.save(B, fatigue=65), B))
        self.assertIn("train@training ground", agent.options(self.save(B, fatigue=65, anger=80), B))
        # Anger drives nobody to serve tables.
        self.assertNotIn("work@inn", agent.options(self.save(B, fatigue=75, anger=80), B))
        after = self.do(self.save(B, anger=80), "train", B)["anger"]
        self.assertLess(after, self.do(self.save(B, anger=80), "study", B)["anger"]-10)

    def test_only_the_angry_and_only_at_someone_there(self):
        self.assertNotIn("shout@"+B, agent.options(self.save(here=[B]), A))
        self.assertNotIn("shout@"+B, agent.options(self.save(anger=80), A))
        db = self.save(here=[B], anger=80)
        self.assertIn("That hurts Knight, who will remember it", agent.options(db, A)["shout@"+B][0])
        with db:
            change(db, B, sleepiness=90)
            sim.start(db, "sleep", B)
        self.assertNotIn("shout@"+B, agent.options(db, A))

    def test_whoever_was_slapped_can_shout_back(self):
        import world
        db = self.save(here=[B])
        world.apply_change(db, world.load(db), dict(kind="struck", actor=A, target=B))
        self.assertIn("shout@"+B, agent.options(db, A))
        self.assertNotIn("shout@"+A, agent.options(db, B))

    def test_robbed(self):
        from simulation import theft
        db = self.save()
        with db:
            theft.take(db, START, B, A, 4)
            theft.notice(db, A, START)
            self.assertEqual(profile(db, A)["anger"], theft.ANGERS)
            theft.confess(db, B, A, START, "camp")
        self.assertEqual(profile(db, A)["anger"], 2*theft.ANGERS)

    def shouted(self):
        db = self.save(here=[B, SEES], anger=80)
        before = perspective(db, B).relationships[A]
        with db:
            sim.carry_out(db, perspective(db, A), dict(choice="shout@"+B, kind=shouting.VERB, place="camp", thought="Enough.", say="Leave me alone!"))
        return db, before

    def test_what_it_leaves_behind(self):
        db, before = self.shouted()
        after = perspective(db, B).relationships[A]
        self.assertEqual((profile(db, A)["anger"], profile(db, B)["anger"]), (65, 25))
        self.assertLess(after["trust"], before["trust"])
        self.assertEqual(after["resentment"], before["resentment"]+shouting.RESENT)
        self.assertIn("You shouted at Knight just now.", context(db, A)["Memories"])
        self.assertIn("Cleric shouted at you just now.", context(db, B)["Memories"])
        self.assertIn("You saw that Cleric shouted at Knight just now.", context(db, SEES)["Memories"])
        self.assertTrue(any("angry" in line and "since Cleric shouted at you" in line for line in context(db, B)["Feelings"]))
        self.assertLess(warmth(db, B, START).get(A, 0), 0)
        self.assertGreaterEqual(warmth(db, A, START).get(B, 0), 0)
        with self.assertRaises(ValueError):
            shouting.shout(db, perspective(db, A), B)
        self.assertNotIn("shout@"+B, agent.options(db, A))

    def test_can_be_apologized_for_and_kept_away_from(self):
        db, _ = self.shouted()
        item, = apologies.incidents(db, A, B, START)
        self.assertEqual(item.description(B), "shouting at Knight")
        self.assertEqual(apologies.incidents(db, B, A, START), [])
        self.assertTrue(distance.can_start(db, B, A))
        self.assertFalse(distance.can_start(db, A, B))

    def test_without_a_model(self):
        def value(anger, **more):
            db = self.save(here=[B], anger=anger, **more)
            return next((s.total for s in social.scores(db, perspective(db, A)) if s.kind == "shout@"+B), None)
        self.assertIsNone(value(shouting.ANGRY-1))
        self.assertGreater(value(100), value(50))
        self.assertGreater(value(80, patience=10), value(80, patience=90))


class Gratitude(Feelings):
    def test_for_whoever_stood_in_front(self):
        from simulation.events import Observation
        from simulation.perception import save
        db = self.save(here=[B], gratitude=60)
        with db:
            save(db, A, Observation("raid:1", START-120, "self", "protected", A, B, "camp", f"{B} protected {A}"))
            db.execute("UPDATE relations SET bond=json_set(bond,'$.trust',95,'$.friendship',95) WHERE source=? AND target=?", (A, B))
        layers = context(db, A)
        self.assertTrue(any("grateful" in line and "Knight protected you" in line for line in layers["Feelings"]), layers["Feelings"])
        self.assertIn("Knight is a close friend, who protected you 2 hours ago.", " ".join(str(v) for v in layers.values()))


del Feelings

if __name__ == "__main__":
    unittest.main()
