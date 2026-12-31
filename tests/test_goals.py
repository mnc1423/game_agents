import sqlite3
import unittest
from unittest.mock import patch

from actions import attempting, exploring
from characters.speech import context
from lab.awareness import START, change, stage
from models import agent
from motivation.goals import GOALS, HOUR, PAUSE, STALLED, chance
from simulation import activities as sim, goals, happenings
from simulation.events import Event
from simulation.knowledge import news
from simulation.memory import memory_text, recall
from simulation.perception import perspective
from tests.test_helping import Plan, TABLES

DAY = 1440


class Aim(Plan):
    """Picks a goal by name, then carries out one kind of action."""
    def __init__(self, goal, act=None):
        super().__init__(act=act)
        self.goal, self.asked = goal, []

    def aim(self, db, actor, keys):
        self.asked.append(keys)
        return dict(choice=self.goal, thought="Because")


class Goals(unittest.TestCase):
    def save(self, actor="Wizard", key="spell", **attrs):
        db = stage(actor, **attrs)
        self.addCleanup(db.close)
        if key:
            with db:
                goals.take(db, actor, key, START, "why")
        return db

    def at(self, db, minute):
        with db:
            db.execute("UPDATE meta SET value=? WHERE key='minute'", (str(minute),))

    def do(self, db, kind, actor="Wizard", place=None, partner=None):
        """One whole activity, on a rested body."""
        with db:
            change(db, actor, fatigue=0, energy=100, sleepiness=0, pain=0)
            event = sim.start(db, kind, actor, place, partner)
        sim.advance(db, event.minute)
        return event

    def progress(self, db, actor="Wizard"):
        return goals.get(db, actor)["progress"]

    def notes(self, db, actor="Wizard"):
        return " ".join(context(db, actor)["Goal"])

    def ready(self, db, actor="Wizard"):
        with db:
            goals.put(db, actor, goals.get(db, actor) | dict(progress=12*HOUR))

    def test_every_goal_can_be_worked_on(self):
        for key, goal in GOALS.items():
            for actor in goal.fits:
                db = self.save(actor, key, coins=30)
                self.assertTrue(self.notes(db, actor).startswith(f"Your goal: {goal.aim}."))
                self.assertTrue([k for k, (text, *_) in agent.options(db, actor).items() if "toward your goal" in text or k.startswith("explore@")], key)

    def test_hours_count_even_when_cut_short(self):
        db = self.save()
        with db:
            sim.start(db, "study", "Wizard")
        sim.advance(db, START+50)
        with db:
            sim.finish(db, sim.current(db, "Wizard"), START+50, "stopped")
        self.assertEqual(self.progress(db), 50)
        self.do(db, "train")
        self.assertEqual(self.progress(db), 50)

    def test_hunger_halves_it(self):
        for hunger, hours in ((60, 2), (70, 1)):
            db = self.save(hunger=hunger)
            told = "until you eat, an hour counts only half" in self.notes(db)
            self.assertEqual(told, hours == 1)
            self.assertEqual("only half as much" in agent.options(db, "Wizard")["study@library"][0], told)
            # Someone who gets very hungry on the way was told nothing, so it counts in full.
            self.do(db, "study")
            self.assertEqual(self.progress(db), hours*HOUR)

    def test_time_before_the_goal_does_not_count(self):
        db = self.save(key=None)
        with db:
            sim.start(db, "study", "Wizard")
        sim.advance(db, START+60)
        with db:
            goals.take(db, "Wizard", "spell", START+60, "why")
        sim.advance(db, START+120)
        self.assertEqual(self.progress(db), 60)

    def test_four_hours_a_day(self):
        db = self.save()
        for hours in (2, 4, 4):
            self.do(db, "study")
            self.assertEqual(self.progress(db), hours*HOUR)
        self.assertIn("4 of 12 hours of study done", self.notes(db))
        self.assertIn("today's are done", self.notes(db))
        self.assertNotIn("toward your goal", agent.options(db, "Wizard")["study@library"][0])
        self.at(db, START+DAY)
        self.assertIn("toward your goal", agent.options(db, "Wizard")["study@library"][0])

    def test_together_goes_faster(self):
        db = self.save()
        with db:
            change(db, "Cleric", location="camp")
            for name, other in (("Wizard", "Cleric"), ("Cleric", "Wizard")):
                sim.start(db, "study", name, "library", other)
        sim.advance(db, START+120)
        self.assertEqual(self.progress(db), 180)

    def test_the_last_step(self):
        db = self.save()
        self.assertNotIn("attempt@library", agent.options(db, "Wizard"))
        self.ready(db)
        self.assertIn("cast the difficult spell for real", agent.options(db, "Wizard")["attempt@library"][0])
        self.assertIn("What is left is to cast the difficult spell for real.", self.notes(db))
        with patch.object(happenings, "roll", return_value=99):
            self.do(db, "attempt")
        self.assertEqual(self.progress(db), 8*HOUR)
        self.assertIn("You tried to cast the difficult spell for real just now and failed.", self.notes(db))
        self.ready(db)
        with db:
            change(db, "Knight", location="library")
        with patch.object(happenings, "roll", return_value=0):
            self.do(db, "attempt")
        self.assertFalse(goals.get(db, "Wizard").get("key"))
        self.assertEqual(self.notes(db), "")
        self.assertIn("You mastered a difficult spell 4 hours ago.", [memory_text("Wizard", e) for e in recall(db, "Wizard", START+400)])
        self.assertIn("mastered", " ".join(memory_text("Knight", e) for e in recall(db, "Knight", START+400)))
        self.assertNotIn("spell", goals.candidates(db, "Wizard", START+400))

    def test_leaving_the_last_step_early_decides_nothing(self):
        db = self.save()
        self.ready(db)
        with db:
            sim.start(db, "attempt", "Wizard")
        sim.advance(db, START+30)
        with db:
            sim.finish(db, sim.current(db, "Wizard"), START+30, "stopped")
        self.assertEqual(goals.get(db, "Wizard")["tries"], 0)

    def test_better_odds_when_rested_and_after_trying(self):
        fresh, worn = (dict(fatigue=f, energy=100-f, sleepiness=0, pain=0, confidence=50) for f in (0, 50))
        self.assertGreater(chance(fresh, 0), chance(worn, 0))
        self.assertGreater(chance(worn, 2), chance(worn, 0))

    def test_exploring(self):
        db = self.save("Ranger", "trails")
        for n, part in enumerate(exploring.weather.PARTS):
            self.assertIn("explore@"+part, agent.options(db, "Ranger"))
            self.do(db, "explore", "Ranger", part)
            self.assertNotIn("explore@"+part, agent.options(db, "Ranger"))
            self.assertEqual(perspective(db, "Ranger").location, "camp")
            if n == 0:
                self.assertIn("1 of 3 parts explored", self.notes(db, "Ranger"))
                self.assertFalse([k for k in agent.options(db, "Ranger") if k.startswith("explore")])
                self.assertIn("explore: you have already explored a new part today", agent.limits(db, "Ranger"))
            self.at(db, START+(n+1)*DAY)
        self.assertFalse(goals.get(db, "Ranger").get("key"))
        self.assertTrue(db.execute("SELECT 1 FROM observations WHERE observer='Ranger' AND kind='achieved'").fetchone())
        self.assertFalse([k for k in agent.options(self.save("Ranger", "stone"), "Ranger") if k.startswith("explore")])

    def test_exploring_finds_someone_lost(self):
        db = self.save("Ranger", "trails")
        with db:
            happenings.trigger(db, "missing")
            name, part = (goals.json.loads(db.execute("SELECT value FROM meta WHERE key='missing'").fetchone()[0])[k] for k in ("name", "part"))
        if name == "Ranger":
            self.skipTest("the explorer is the one lost")
        self.do(db, "explore", "Ranger", part)
        self.assertEqual(perspective(db, name).location, "camp")
        self.assertEqual(goals.get(db, "Ranger")["seen"], [part])

    def test_supplies_and_coins(self):
        db = self.save("Cleric", "remedies", coins=30, medicine=2, bandages=1)
        self.assertIn("2 of 2 doses of medicine and 1 of 2 rolls of bandages", self.notes(db, "Cleric"))
        self.assertNotIn("toward your goal", agent.options(db, "Cleric")["buy medicine@town"][0])
        self.do(db, "buy bandages", "Cleric")
        self.assertFalse(goals.get(db, "Cleric").get("key"))
        db = self.save("Knight", "savings", coins=33)
        self.do(db, "work", "Knight")
        self.assertFalse(goals.get(db, "Knight").get("key"))

    def test_food_brought(self):
        db = self.save("Knight", "stores")
        self.do(db, "gather", "Knight")
        self.assertIn("3 of 12 portions brought", self.notes(db, "Knight"))
        with db:
            change(db, "Knight", hunger=60)
        self.do(db, "eat", "Knight")
        self.assertEqual(self.progress(db, "Knight"), 3)

    def test_the_model_picks(self):
        db = self.save(key=None)
        mind = Aim("herbs", act="study@library")
        with db:
            sim.set_auto(db, False)
            db.execute("UPDATE meta SET value='1' WHERE key='autonomous'")
            sim.choose_next(db, "Wizard", mind)
        self.assertEqual(mind.asked, [["spell", "herbs", "savings"]])
        self.assertEqual(goals.get(db, "Wizard")["key"], "herbs")
        self.assertEqual(sim.current(db, "Wizard").kind, "study")

    def test_wanting_nothing_for_now(self):
        db = self.save(key=None)
        mind = Aim("none", act="study@library")
        with db:
            db.execute("UPDATE meta SET value='1' WHERE key='autonomous'")
            sim.choose_next(db, "Wizard", mind)
        self.assertFalse(goals.get(db, "Wizard").get("key"))
        self.at(db, START+PAUSE-1)
        self.assertFalse(goals.choosing(db, perspective(db, "Wizard")))
        self.at(db, START+PAUSE)
        self.assertTrue(goals.choosing(db, perspective(db, "Wizard")))

    def test_giving_up(self):
        db = self.save()
        self.assertNotIn(goals.GIVE_UP, agent.options(db, "Wizard"))
        self.at(db, START+DAY)
        self.assertIn(goals.GIVE_UP, agent.options(db, "Wizard"))

        class Quit(Aim):
            def __call__(self, db, actor):
                self.act = goals.GIVE_UP if goals.GIVE_UP in agent.options(db, actor) else "study@library"
                return super().__call__(db, actor)
        with db:
            db.execute("UPDATE meta SET value='1' WHERE key='autonomous'")
            sim.choose_next(db, "Wizard", Quit("herbs"))
        self.assertFalse(goals.get(db, "Wizard").get("key"))
        self.assertEqual(sim.current(db, "Wizard").kind, "study")
        self.assertNotIn("spell", goals.candidates(db, "Wizard", START+DAY))

    def test_scores_give_up_only_after_days_without_progress(self):
        goal = dict(key="spell", since=START, last=START+DAY)
        self.assertFalse(goals.stalled(goal, START+STALLED))
        self.assertTrue(goals.stalled(goal, START+DAY+STALLED))

    def test_danger_comes_first(self):
        db = self.save()
        self.ready(db)
        with db:
            happenings.trigger(db, "attack")
        while not perspective(db, "Wizard").attributes.get("raid"):
            sim.advance(db, sim.Clock(db).minute+10)
        self.assertFalse([k for k in agent.options(db, "Wizard") if k.startswith(("attempt", "study", goals.GIVE_UP))])
        self.assertEqual(goals.get(db, "Wizard")["key"], "spell")

    def test_others_know_only_when_told(self):
        db = self.save()
        with db:
            change(db, "Knight", location="camp")
        self.assertNotIn("spell", str(context(db, "Knight")))
        said = news(db, "Wizard", "Knight", START)
        self.assertEqual(list(said.values()), ["You set out to master a difficult spell just now."])
        with db:
            sim.talk(db, "Wizard", "Knight", Plan(f"tell:{next(iter(said))}", "talk", "end"), "")
        self.assertIn("Wizard told you that they set out to master a difficult spell", str(context(db, "Knight")["Memories"]))

    def test_prompt(self):
        db = self.save()
        with patch.object(agent, "request", return_value=dict(choice="herbs", thought="Why not")) as ask:
            self.assertEqual(agent.aim("m", db, "Wizard", ["spell", "herbs"], base="")["choice"], "herbs")
        user = ask.call_args.args[2]
        self.assertIn("- none: nothing in particular for now", user)
        self.assertIn("- spell: master a difficult spell. Takes 12 hours of study", user)

    def test_restart(self):
        def village():
            db = stage("Wizard")
            self.addCleanup(db.close)
            with db:
                for name in ("Knight", "Cleric", "Ranger"):
                    change(db, name, location="camp")
                sim.set_auto(db, True)
            return db
        whole, steps = village(), village()
        sim.advance(whole, START+4*DAY)
        for i in range(1, 17):
            sim.advance(steps, START+i*360)
            if i == 7:
                copy = sqlite3.connect(":memory:")
                self.addCleanup(copy.close)
                steps.backup(copy)
                steps = copy
        self.assertTrue(whole.execute("SELECT 1 FROM observations WHERE kind='achieved'").fetchone())
        for table in TABLES:
            fields = "id,actor,target,note" if table == "journal" else "*"
            query = f"SELECT {fields} FROM {table} ORDER BY rowid"
            self.assertEqual(whole.execute(query).fetchall(), steps.execute(query).fetchall(), table)
