import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

import world
from actions import defending
from characters.speech import context
from lab.awareness import NAMES, START, change, stage
from models import agent
from simulation import activities as sim, attack, happenings, reviews
from simulation.knowledge import news, share
from simulation.perception import perspective
from tests.test_helping import TABLES

RAID = START + defending.WARNING


class Attack(unittest.TestCase):
    def setUp(self):
        self.db = stage("Knight")
        self.addCleanup(self.db.close)

    def change(self, name, **values):
        with self.db:
            change(self.db, name, **values)

    def approach(self, strength=100):
        with self.db:
            happenings.trigger(self.db, "attack")
            attack.put(self.db, attack.now(self.db) | dict(strength=strength))

    def situation(self, name="Knight"):
        return " ".join(context(self.db, name)["Situation"])

    def fight(self, **choices):
        """Let the attack begin, make everyone's choice and see it through."""
        sim.advance(self.db, RAID)
        for name, kind in choices.items():
            with self.db:
                if kind in NAMES:
                    attack.protect(self.db, perspective(self.db, name), kind)
                else:
                    sim.start(self.db, kind, name)
        sim.advance(self.db, RAID+defending.LASTS)

    def attrs(self, name="Knight"):
        return perspective(self.db, name).attributes

    def kinds(self, name):
        return {k for k, in self.db.execute("SELECT kind FROM observations WHERE observer=?", (name,))} & {"fought", "protected", "deserted", "attacked"}

    def test_only_the_forest_shows_tracks(self):
        self.change("Ranger", location="forest")
        self.approach()
        self.assertIn("tracks of", self.situation("Ranger"))
        self.assertNotIn("tracks", self.situation())
        self.assertNotIn("prepare defenses@camp", agent.options(self.db, "Knight"))
        with self.assertRaises(ValueError):
            self.approach()
        self.change("Ranger", location="camp")
        with self.db:
            key = next(iter(news(self.db, "Ranger", "Knight", START)))
            self.db.execute("UPDATE meta SET value='1' WHERE key='autonomous'")
            sim.start(self.db, "study", "Knight")
            change(self.db, "Ranger", location="library")
            share(self.db, "Ranger", "Knight", key, START, "library")
        self.assertIn("Ranger told you that there were fresh tracks", reviews.pending_reason(self.db, "Knight")["fact"])

    def test_choices_during_an_attack(self):
        self.change("Cleric", location="camp", sleepiness=90)
        self.approach()
        sim.advance(self.db, RAID-60)
        with self.db:
            sim.start(self.db, "sleep", "Cleric", "camp")
        sim.advance(self.db, RAID)
        self.assertEqual(set(agent.options(self.db, "Cleric")), {"defend@camp", "hide@camp", "flee@inn", "protect@Knight", "hide behind@Knight"})
        self.assertIn("attacking the camp right now", self.situation("Cleric"))
        self.assertNotIn("attacking", self.situation("Wizard"))
        self.assertNotIn("raid", self.attrs("Wizard"))
        with self.db:
            attack.protect(self.db, perspective(self.db, "Knight"), "Cleric")
        self.assertIn("Knight is fighting them and protecting you.", self.situation("Cleric"))
        self.assertNotIn("protect@Knight", agent.options(self.db, "Cleric"))
        self.assertNotIn("hide behind@Knight", agent.options(self.db, "Cleric"))
        with self.assertRaises(ValueError), self.db:
            sim.start(self.db, "rest", "Cleric", "camp")

    def test_winning_together(self):
        self.change("Cleric", location="camp")
        self.change("Ranger", location="camp")
        self.approach(100)
        food = self.db.execute("SELECT value FROM meta WHERE key='food'").fetchone()
        before = perspective(self.db, "Cleric").relationships["Knight"]["trust"]
        self.fight(Knight="defend", Cleric="defend", Ranger="flee")
        self.assertEqual(self.db.execute("SELECT value FROM meta WHERE key='food'").fetchone(), food)
        self.assertEqual({n: self.kinds(n) for n in NAMES}, dict(Wizard=set(), Knight={"fought", "deserted", "attacked"},
                                                                 Cleric={"fought", "deserted", "attacked"}, Ranger={"deserted"}))
        self.assertIn("Ranger fled the attack on the camp and left you behind", " ".join(context(self.db, "Knight")["Memories"]))
        self.assertLess(perspective(self.db, "Knight").warmth["Ranger"], 0)
        self.assertEqual(self.attrs("Ranger")["location"], "inn")
        self.assertEqual(self.attrs("Ranger")["health"], 100)
        self.assertLess(self.attrs("Knight")["health"], 100)
        self.assertGreater(perspective(self.db, "Cleric").relationships["Knight"]["trust"], before)
        self.assertFalse(attack.now(self.db))

    def test_protection(self):
        self.change("Cleric", location="camp")
        self.approach(130)
        self.fight(Knight="Cleric", Cleric="hide")
        self.assertEqual(self.attrs("Cleric")["health"], 100)
        self.assertIn("Knight protected you when the camp was attacked", " ".join(context(self.db, "Cleric")["Memories"]))
        self.assertGreater(perspective(self.db, "Cleric").warmth["Knight"], 0)

    def test_hiding_behind_someone(self):
        for stance, safe in (("defend", True), ("flee", False)):
            db = self.db = stage("Knight")
            self.addCleanup(db.close)
            self.change("Cleric", location="camp")
            self.change("Ranger", location="camp")
            self.approach(130)
            sim.advance(db, RAID)
            with db:
                self.assertIn("who has not decided what to do yet", agent.options(db, "Cleric")["hide behind@Knight"][0])
                sim.carry_out(db, perspective(db, "Cleric"), dict(choice="hide behind@Knight", kind="hide behind", place="camp", thought="I am scared.", say="Stay there!"))
            self.assertIn("Cleric is hiding behind you.", self.situation())
            # One person at a time, nobody else can step in front of them, and they cannot be in front of others.
            self.assertFalse({"hide behind@Knight", "hide behind@Cleric", "protect@Cleric"} & set(agent.options(db, "Ranger")))
            self.assertFalse({"hide behind@Cleric", "protect@Cleric", "protect@Ranger"} & set(agent.options(db, "Knight")))
            with db:
                sim.start(db, stance, "Knight")
                sim.start(db, "hide", "Ranger")
            for minute in range(RAID+defending.SLOT, RAID+defending.LASTS, defending.SLOT):
                sim.advance(db, minute)
                # Those who hide decide again, those who fight see it through.
                self.assertIn("defend@camp", agent.options(db, "Cleric"))
                with db:
                    if safe:
                        attack.hide_behind(db, perspective(db, "Cleric"), "Knight")
            sim.advance(db, RAID+defending.LASTS)
            self.assertEqual("protected" in self.kinds("Cleric"), safe)
            self.assertIn("hid from an attack behind Knight for " + ("30" if safe else "10"), " ".join(context(db, "Cleric")["Today"]))
            if safe:
                self.assertEqual(self.attrs("Cleric")["health"], 100)
                self.assertLess(self.attrs()["health"], 80)

    def test_defenses_help(self):
        results = []
        for prepared in (0, 2):
            db = stage("Knight")
            self.addCleanup(db.close)
            with db:
                happenings.trigger(db, "attack")
                attack.put(db, attack.now(db) | dict(strength=100, prepared=prepared))
            sim.advance(db, RAID)
            with db:
                sim.start(db, "defend", "Knight")
            sim.advance(db, RAID+30)
            results.append((attack.aftermath(db)["fact"].split(" and ")[1], sim.overview(db)["driven_off"]))
        # The page shows them cheering after an attack that was driven off.
        self.assertEqual(results, [("took 3 portions of food", None), ("were driven off", RAID+30)])

    def test_preparing(self):
        self.change("Knight", location="forest")
        self.approach()
        with self.db:
            sim.start(self.db, "prepare defenses", "Knight")
        sim.advance(self.db, START+90)
        self.assertEqual(attack.now(self.db)["prepared"], 1)
        self.assertIn("half ready", self.situation())
        with self.db:
            sim.start(self.db, "prepare defenses", "Knight")
        sim.advance(self.db, START+180)
        self.assertIn("prepare defenses: the defenses are ready", agent.impossible(self.db, "Knight"))

    def test_nobody_dies(self):
        self.change("Knight", health=18)
        self.approach(130)
        self.fight(Knight="defend")
        self.assertGreaterEqual(self.attrs("Knight")["health"], defending.LOWEST)

    def test_an_empty_camp(self):
        self.change("Knight", location="library")
        self.approach()
        sim.advance(self.db, RAID+defending.LASTS)
        self.assertNotIn("attacked", self.kinds("Knight"))
        with self.db:
            change(self.db, "Knight", fatigue=30)
            sim.start(self.db, "rest", "Knight", "camp")
        self.assertIn("attacked the camp and took 3 portions of food", " ".join(context(self.db, "Knight")["Memories"]))

    def test_same_result_in_small_steps_and_after_restarts(self):
        def copy(db):
            fresh = sqlite3.connect(":memory:")
            self.addCleanup(fresh.close)
            fresh.deserialize(db.serialize())
            return fresh

        def dump(db):
            return [db.execute("SELECT %s FROM %s ORDER BY rowid" % (
                "actor,target,note" if t == "journal" else "*", t)).fetchall() for t in TABLES]
        for seed in ("4", "5"):
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder)/"save.db"
                world.init(path)
                with closing(sqlite3.connect(path)) as disk:
                    disk.execute("UPDATE meta SET value=? WHERE key='seed'", (seed,))
                    disk.commit()
                    whole = copy(disk)
            with whole:
                sim.set_auto(whole, True)
            sim.advance(whole, 1200)
            with whole:
                happenings.trigger(whole, "attack")
            steps = copy(whole)
            sim.advance(whole, 3*1440)
            for minute in range(1200, 3*1440, 47):
                sim.advance(steps, minute)
                if minute % 5 == 0:
                    steps = copy(steps)
            sim.advance(steps, 3*1440)
            self.assertEqual(dump(whole), dump(steps))
            self.assertTrue(attack.aftermath(whole))
            self.assertGreaterEqual(min(json.loads(p)["health"] for p, in whole.execute("SELECT profile FROM characters")), defending.LOWEST)


if __name__ == "__main__":
    unittest.main()
