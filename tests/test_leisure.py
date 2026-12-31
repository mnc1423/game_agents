from dataclasses import replace
import unittest

from actions import attempting, boredom, leisure
from characters.speech import context
from lab.awareness import stage
from models import why
from models.agent import notes, options
from actions import food
from simulation import activities as sim, goals
from simulation.perception import perspective

PLACES = {leisure.FISH: "river", leisure.SWIM: "waterfall", leisure.DICE: "inn", leisure.MUSIC: "camp"}


class Leisure(unittest.TestCase):
    def setUp(self):
        self.db = stage("Knight", mood=50, stress=40)
        self.addCleanup(self.db.close)

    def do(self, kind, place=None):
        """Do it to the end, then start the next thing as fresh as before."""
        with self.db:
            event = sim.start(self.db, kind, "Knight", place)
        sim.advance(self.db, event.minute)
        with self.db:
            self.db.execute("UPDATE characters SET profile=json_set(profile,'$.fatigue',0,'$.energy',100,'$.pain',0,'$.mood',50) WHERE name='Knight'")

    def bored(self):
        return perspective(self.db, "Knight").attributes.get("bored", {})

    def test_every_pastime_is_offered_and_lifts_the_mood(self):
        for kind, place in PLACES.items():
            self.assertIn(f"{kind}@{place}", options(self.db, "Knight"))
            with self.db:
                event = sim.start(self.db, kind, "Knight", place)
            before = perspective(self.db, "Knight").attributes["mood"]
            sim.advance(self.db, event.minute)
            self.assertGreater(perspective(self.db, "Knight").attributes["mood"], before, kind)

    def test_a_trip_to_the_water_ends_at_camp_with_a_fish(self):
        stock = food.stock(self.db)
        self.do(leisure.FISH, "river")
        self.assertEqual((food.stock(self.db), perspective(self.db, "Knight").location), (stock+leisure.CATCH, "camp"))

    def test_not_in_a_storm_or_too_hurt(self):
        for change in (dict(storm=True), dict(health=5), dict(illness=90)):
            view = perspective(self.db, "Knight")
            view.attributes.update(change)
            self.assertFalse(leisure.KINDS[leisure.FISH].propose(view), change)
            self.assertTrue(leisure.KINDS[leisure.MUSIC].propose(view), change)

    def test_the_same_thing_for_hours_gets_dull(self):
        self.do("train")
        self.assertEqual(self.bored(), {})
        self.do("train")
        self.assertEqual(self.bored(), {"train": dict(level=20, minutes=240)})
        self.do("train")
        self.assertEqual(self.bored()["train"]["level"], 60)
        self.assertIn("bored of training after 6 hours of it in the last day", context(self.db, "Knight")["Feelings"])
        self.assertIn("You are bored of it by now", options(self.db, "Knight")["train@training ground"][0])
        with self.db:
            event = sim.start(self.db, "train", "Knight")
        sim.advance(self.db, event.minute)
        self.assertLess(perspective(self.db, "Knight").attributes["mood"], 50)

    def test_fun_in_between_helps(self):
        for _ in range(3):
            self.do("train")
        self.do(leisure.FISH, "river")
        self.assertEqual(self.bored(), {"train": dict(level=20, minutes=360)})

    def test_it_passes_after_a_day(self):
        for _ in range(3):
            self.do("train")
        with self.db:
            sim.set_auto(self.db, False)
        sim.advance(self.db, perspective(self.db, "Knight").minute+boredom.SPAN)
        self.assertEqual(self.bored(), {})

    def test_boredom_is_part_of_the_state_on_the_pages(self):
        for _ in range(3):
            self.do("train")
        part = next(p for p in why.now(self.db, "Knight", "Training has become monotonous.") if p["key"] == "bored")
        self.assertEqual((part["group"], part["mentioned"]), (why.STATE, True))
        self.assertIn("bored of training", notes(self.db, "Knight")[1])

    def test_goals_can_be_reached_by_fishing_and_music(self):
        for key, kind in (("pike", leisure.FISH), ("song", leisure.MUSIC)):
            with self.db:
                goals.take(self.db, "Knight", key, perspective(self.db, "Knight").minute, "test")
            self.do(kind, PLACES[kind])
            goal = perspective(self.db, "Knight").attributes["goal"]
            self.assertEqual(next(s.parts["goal"] for s in sim.scores_for(self.db, perspective(self.db, "Knight")) if s.kind == kind), 10)
            self.assertEqual(goal["progress"], leisure.KINDS[kind].minutes)
            self.assertIn("Counts toward your goal", options(self.db, "Knight")[f"{kind}@{PLACES[kind]}"][0])

    def test_the_pike_is_not_caught_in_the_dark(self):
        view = perspective(self.db, "Knight")
        view.attributes["goal"] = dict(key="pike", ready=True)
        for hour, possible in ((12, True), (23, False)):
            self.assertEqual(bool(attempting.propose(replace(view, minute=hour*60))), possible)


if __name__ == "__main__":
    unittest.main()
