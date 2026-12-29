import sqlite3
import tempfile
import unittest
from pathlib import Path
from collections import Counter
from unittest.mock import patch

import world
from lab.awareness import NAMES, START, change, stage
from models import agent
from motivation.utility import SPREAD_WEIGHTS, Score, choose, spread
from simulation import activities as sim, reviews
from simulation.events import Event
from simulation.perception import record, tell
from tests.test_helping import Plan, TABLES


class Reconsider(unittest.TestCase):
    def save(self, **attrs):
        db = stage("Wizard", **attrs)
        self.addCleanup(db.close)
        with db:
            db.execute("UPDATE meta SET value='1' WHERE key='autonomous'")
            sim.start(db, "study", "Wizard")
        return db

    def friend(self, db, name="Knight"):
        db.execute("""UPDATE relations SET bond=json_set(bond,'$.trust',75,'$.friendship',75)
                      WHERE source='Wizard' AND target=?""", (name,))

    def pending(self, db):
        return reviews.pending_reason(db, "Wizard")

    def test_arrivals(self):
        for attrs, kind in [({"health": 55}, "hurt"), ({"pain": 45}, "hurt"),
                            ({"fatigue": 60}, "tired"), ({"hunger": 60}, "hungry"), ({}, "friend")]:
            with self.subTest(kind=kind):
                db = self.save()
                with db:
                    if not attrs:
                        self.friend(db)
                    change(db, "Knight", **attrs)
                    sim.start(db, "study", "Knight")
                self.assertEqual(self.pending(db)["kind"], kind)

    def test_hourly(self):
        for attrs, kind in [({"hunger": 65}, "hunger"), ({"sleepiness": 81}, "sleepiness"),
                            ({"energy": 21, "sleepiness": 85}, "exhausted")]:
            with self.subTest(kind=kind):
                db = self.save(**attrs)
                sim.advance(db, START+59)
                self.assertIsNone(self.pending(db))
                sim.advance(db, START+60)
                self.assertEqual(self.pending(db)["kind"], kind)
                if kind == "hunger":
                    sim.advance(db, START+70)
                    self.assertIn(sim.current(db, "Wizard").kind, ("eat", "dine"))
                    self.assertIn("hungry", sim.overview(db)["characters"][0]["reason"])
                    self.assertTrue(db.execute("SELECT 1 FROM journal WHERE note LIKE '%left%hungry%'").fetchone())

    def test_hungry_at_camp_eats_there(self):
        db = stage("Wizard", hunger=65, fatigue=60)
        self.addCleanup(db.close)
        with db:
            db.execute("UPDATE meta SET value='1' WHERE key='autonomous'")
            sim.start(db, "rest", "Wizard", "camp")
            reviews.schedule(db, "Wizard", "hunger", "Wizard", "You feel very hungry.")
            change(db, "Wizard", hunger=75)
        sim.advance(db, START+10)
        self.assertEqual(sim.current(db, "Wizard").kind, "eat")
        self.assertTrue(db.execute("SELECT 1 FROM journal WHERE note LIKE '%stopped rest early%hungry%'").fetchone())

    def test_arrival_is_no_excuse_to_leave(self):
        for seed in range(20):
            db = self.save(hunger=65, compassion=0, sociability=0)
            with db:
                db.execute("UPDATE meta SET value=? WHERE key='seed'", (str(seed),))
                self.friend(db)
                sim.start(db, "study", "Knight")
            sim.advance(db, START+10)
            self.assertFalse(db.execute("SELECT 1 FROM journal WHERE note LIKE '%left the library early%'").fetchone())

    def test_new_signs(self):
        for place in ("library", "camp"):
            db = self.save()
            with db:
                change(db, "Knight", location=place, hunger=55)
            sim.advance(db, START+60)
            self.assertEqual(bool(self.pending(db)), place == "library")
            if place == "library":
                self.assertIn("Knight now looks hungry", self.pending(db)["fact"])

    def test_visible_changes_during_study(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        path = Path(folder) / "save.db"
        db = sqlite3.connect(path)
        self.addCleanup(db.close)
        self.save().backup(db)
        with db:
            sim.start(db, "study", "Knight")
        for revision, attrs in enumerate((dict(fatigue=60), dict(health=60), dict(health=40))):
            world.snapshot(path, dict(kind="edit", actor="Knight", target="Wizard", revision=revision, values=attrs))
            if revision == 0:
                self.assertEqual(self.pending(db)["kind"], "tired")
                sim.advance(db, START+10, Plan())
            elif revision == 1:
                self.assertIsNone(self.pending(db))
            else:
                self.assertEqual(self.pending(db)["kind"], "badly hurt")
                sim.advance(db, START+20, Plan())
                self.assertEqual(reviews.get(db, "reviews:Wizard")["last"], START+20)

    def test_news(self):
        for kind, value in [("rescued", 50), ("betrayed", -60), ("rescued", 0), ("failure", 50)]:
            db = self.save()
            with db:
                change(db, "Knight", location="camp")
                record(db, Event("news", START, kind, "Cleric", "camp", "Ranger"))
                key, = db.execute("SELECT id FROM observations WHERE observer='Knight' AND event_id='news'").fetchone()
                change(db, "Knight", location="library")
                db.execute("""UPDATE relations SET bond=json_set(bond,'$.trust',?,'$.friendship',50)
                              WHERE source='Wizard' AND target='Ranger'""", (50+max(0, value),))
                if value < 0:
                    db.execute("UPDATE relations SET bond=json_set(bond,'$.resentment',30) WHERE target='Ranger'")
                self.assertIsNone(self.pending(db))
                tell(db, "Knight", "Wizard", key)
            if value and kind != "failure":
                self.assertIn("Knight told you Cleric was "+kind, self.pending(db)["fact"])
            else:
                self.assertIsNone(self.pending(db))

    def test_restart_and_model(self):
        db = self.save()
        with db:
            change(db, "Knight", health=60)
            sim.start(db, "study", "Knight")
        copy = sqlite3.connect(":memory:")
        self.addCleanup(copy.close)
        db.backup(copy)
        with patch.object(agent, "request", return_value=dict(choice="stay", thought="Busy.", say="Later.")) as request:
            sim.advance(copy, START+10, agent.Mind("local", ""))
            self.assertIn("Knight just arrived, and looks hurt.", request.call_args.args[1])
            self.assertIn("stay", request.call_args.args[2])
        with patch.object(agent, "request", side_effect=OSError), patch.object(
                sim, "review_choice", wraps=sim.review_choice) as scores:
            sim.advance(db, START+10, agent.Mind("local", ""))
            self.assertEqual(scores.call_args.args[-1]["kind"], "hurt")

    def test_chat_and_invitation(self):
        for plan in (Plan("talk", "talk", "end", act="talk@Knight"),
                     Plan("invite:train@training ground", "accept:train@training ground", act="talk@Knight")):
            db = self.save()
            original = sim.current(db, "Wizard")
            with db:
                self.friend(db)
                db.execute("UPDATE relations SET bond=json_set(bond,'$.trust',100) WHERE target='Wizard'")
                sim.start(db, "study", "Knight")
            sim.advance(db, START+90, plan)
            self.assertEqual(db.execute("SELECT count(*) FROM events WHERE kind='react'").fetchone(), (1,))
            if plan.choices[0] == "talk":
                self.assertEqual(sim.current(db, "Wizard"), original)
            else:
                self.assertEqual(sim.current(db, "Wizard").kind, "train")
                self.assertIn("Knight just arrived", sim.overview(db)["characters"][0]["reason"])

    def test_scores_chat(self):
        db = self.save(sociability=100)
        with db:
            self.friend(db)
            sim.start(db, "study", "Knight")
        with patch.object(sim.social, "turn", side_effect=Plan("talk", "talk", "end").turn) as turn:
            sim.advance(db, START+10)
            self.assertEqual(turn.call_count, 3)
        self.assertEqual(sim.current(db, "Wizard").minute, START+120)

    def test_help(self):
        db = self.save(compassion=100)
        with db:
            change(db, "Knight", health=35, pride=0)
            sim.start(db, "study", "Knight")
        sim.advance(db, START+10)
        self.assertEqual(list(db.execute("SELECT kind FROM events WHERE done=0 ORDER BY seq")), [("tend",), ("tended",)])
        for name in ("Wizard", "Knight"):
            reviews.schedule(db, name, "resent", "Cleric", "Cleric arrived.")
            self.assertIsNone(reviews.pending_reason(db, name))

    def test_quiet_and_repeat(self):
        db = self.save()
        with db:
            self.friend(db)
            sim.start(db, "study", "Knight")
        sim.advance(db, START+10, Plan())
        for kind, person, expected in [("friend", "Cleric", False), ("hurt", "Knight", False),
                                       ("badly hurt", "Knight", True), ("resent", "Cleric", True)]:
            reviews.schedule(db, "Wizard", kind, person, "Arrival.")
            self.assertEqual(bool(self.pending(db)), expected)
            db.rollback()
        sim.advance(db, START+60)
        reviews.schedule(db, "Wizard", "friend", "Knight", "Knight arrived.")
        self.assertIsNone(self.pending(db))
        reviews.schedule(db, "Wizard", "friend", "Cleric", "Cleric arrived.")
        self.assertTrue(self.pending(db))
        for kind in ("friend", "resent", "badly hurt"):
            reason = dict(kind=kind, person="Knight")
            history = {kind+":Knight": 10}
            self.assertFalse(reviews.allowed(history, reason, 249))
            self.assertTrue(reviews.allowed(history, reason, 250))

    def test_sleep_and_meals(self):
        for kind in ("eat", "sleep"):
            db = stage("Wizard", sleepiness=90, hunger=60)
            self.addCleanup(db.close)
            with db:
                db.execute("UPDATE meta SET value='1' WHERE key='autonomous'")
                sim.start(db, kind, "Wizard", "camp")
                change(db, "Knight", health=30, fatigue=20)
                sim.start(db, "rest", "Knight", "camp")
            self.assertIsNone(self.pending(db))

    def test_progress_and_old_event(self):
        for elapsed in (0, 90, 95):
            db = self.save()
            sim.advance(db, START+elapsed)
            with db:
                db.execute("UPDATE relations SET bond=json_set(bond,'$.resentment',100) WHERE target='Knight'")
                sim.start(db, "study", "Knight")
                self.assertEqual(bool(self.pending(db)), elapsed < 95)
                db.execute("DELETE FROM meta WHERE key='review:Wizard'")
            sim.advance(db, START+elapsed+10)
            self.assertEqual(sim.current(db, "Wizard").kind, "study" if elapsed else "train")

    def test_slicing(self):
        db = self.save(hunger=65)
        other = sqlite3.connect(":memory:")
        self.addCleanup(other.close)
        db.backup(other)
        sim.advance(db, START+360)
        for minute in range(5, 361, 5):
            sim.advance(other, START+minute)
        for table in TABLES:
            fields = "id,actor,target,note" if table == "journal" else "*"
            query = f"SELECT {fields} FROM {table} ORDER BY rowid"
            self.assertEqual(list(db.execute(query)), list(other.execute(query)), table)

    def test_spread(self):
        traits = world.load(self.save()).nodes
        widths = {name: spread(traits[name]) for name in NAMES}
        self.assertEqual(max(widths, key=widths.get), "Ranger")
        self.assertEqual(min(widths.values()), widths["Wizard"])
        for direction, bound in [(1, 12), (-1, 3)]:
            attrs = {k: 100 if v*direction > 0 else 0 for k, v in SPREAD_WEIGHTS.items()}
            self.assertEqual(spread(attrs), bound)
            scores = [Score("eat", 60, {}), Score("study", 59-bound, {})]
            for seed in range(50):
                self.assertEqual(choose(scores, seed, "Wizard", 0, attrs), ("eat", {}))

    def test_week(self):
        db = stage("Wizard")
        self.addCleanup(db.close)
        with db:
            db.execute("UPDATE meta SET value='0' WHERE key='minute'")
            for name in NAMES:
                change(db, name, location="camp")
            sim.set_auto(db, True)
        hunger = Counter()
        for hour in range(1, 169):
            sim.advance(db, hour*60)
            for name, value in db.execute("SELECT name,json_extract(profile,'$.hunger') FROM characters"):
                hunger[name] += value
        for name in NAMES:
            practice = set()
            sleep = 0
            departures = Counter()
            for key, kind, end in db.execute("SELECT event_id,kind,minute FROM events WHERE actor=?", (name,)):
                start = int(key.rsplit(":", 1)[1])
                if kind == "sleep":
                    sleep += min(end, 7*1440)-start
                if kind in ("train", "study") and start < end <= 7*1440:
                    practice.add(start//1440)
            for note, in db.execute("SELECT note FROM journal WHERE actor=? AND note LIKE '% early · %'", (name,)):
                departures[note.split()[1]] += 1
            self.assertLessEqual(max(departures.values(), default=0), 6)
            self.assertEqual(practice, set(range(7)))
            self.assertTrue(6 <= sleep/420 <= 10)
            self.assertLess(hunger[name]/168, 60)
