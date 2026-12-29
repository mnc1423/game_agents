import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

import mindmap
import world
from actions import weather
from characters.speech import context
from lab.awareness import NAMES, START, change, stage
from models import agent
from simulation import activities as sim, happenings, reviews
from simulation.knowledge import news, share, untold
from simulation.memory import recall
from simulation.perception import perspective
from tests.test_helping import TABLES


def dump(db):
    # The journal's created column is the only wall-clock time in a save.
    return [db.execute("SELECT %s FROM %s ORDER BY rowid" % (
        ",".join(r[1] for r in db.execute(f"PRAGMA table_info({t})") if r[1] != "created"), t)).fetchall() for t in TABLES]


class Weather(unittest.TestCase):
    def setUp(self):
        self.db = stage("Wizard")
        self.addCleanup(self.db.close)

    def put(self, auto=False, **places):
        with self.db as db:
            for name, place in places.items():
                change(db, name, location=place)
            db.execute("UPDATE meta SET value=? WHERE key='autonomous'", (str(int(auto)),))

    def trigger(self):
        with self.db as db:
            happenings.trigger(db, "storm")

    def storm(self):
        self.trigger()
        sim.advance(self.db, START + weather.WARNING)

    def knows(self, name):
        a = perspective(self.db, name).attributes
        return a.get("storm") and "storm" or a.get("clouds") and "clouds"

    def attrs(self, name):
        return json.loads(self.db.execute("SELECT profile FROM characters WHERE name=?", (name,)).fetchone()[0])

    def test_phases(self):
        self.trigger()
        self.assertEqual(sim.overview(self.db)["weather"], "clouds")
        with self.assertRaises(ValueError):
            self.trigger()
        sim.advance(self.db, START+119)
        self.assertEqual(weather.now(self.db)["phase"], "clouds")
        self.assertEqual(sim.advance(self.db, START+120), ())
        self.assertEqual(weather.now(self.db)["phase"], "storm")
        with self.assertRaises(ValueError):
            self.trigger()
        end, = self.db.execute("SELECT minute FROM events WHERE kind='clear'").fetchone()
        self.assertTrue(weather.SHORTEST <= end-START-120 <= weather.LONGEST)
        sim.advance(self.db, end)
        self.assertIsNone(sim.overview(self.db)["weather"])
        self.trigger()
        self.assertEqual(self.db.execute("SELECT count(*) FROM journal WHERE note LIKE '%clouds gathered%'").fetchone(), (2,))
        with self.assertRaises(ValueError), self.db:
            happenings.trigger(self.db, "earthquake")

    def test_only_those_outdoors_see_clouds(self):
        self.put(Knight="library", Cleric="inn", Ranger="forest")
        self.trigger()
        self.assertEqual([self.knows(n) for n in NAMES], ["clouds", None, None, "clouds"])
        self.assertIn("Dark clouds", " ".join(context(self.db, "Wizard")["Situation"]))
        self.assertNotIn("clouds", json.dumps(context(self.db, "Knight")).lower())
        # Going outside is enough to notice.
        with self.db:
            sim.start(self.db, "train", "Knight")
        self.assertEqual(self.knows("Knight"), "clouds")

    def test_sleepers_notice_on_waking(self):
        with self.db as db:
            change(db, "Wizard", sleepiness=90)
            sim.start(db, "sleep", "Wizard", "camp")
        sim.advance(self.db, START+420)
        self.trigger()
        self.assertIsNone(self.knows("Wizard"))
        sim.advance(self.db, START+480)
        self.assertEqual(self.knows("Wizard"), "clouds")

    def test_telling(self):
        self.put(auto=True, Wizard="library", Knight="library")
        with self.db as db:
            sim.start(db, "study", "Knight")
            change(db, "Wizard", location="camp")
        self.trigger()
        self.assertEqual(news(self.db, "Wizard", "Knight", START), {})  # The sky is in plain sight at camp.
        self.put(auto=True, Wizard="library")
        (key, text), = news(self.db, "Wizard", "Knight", START).items()
        self.assertEqual(text, "You saw that dark clouds were gathering just now.")
        with self.db as db:
            share(db, "Wizard", "Knight", key, START, "library")
        self.assertEqual(self.knows("Knight"), "clouds")
        self.assertEqual(reviews.pending_reason(self.db, "Knight")["fact"], "Wizard told you dark clouds are gathering.")
        self.assertEqual(untold(self.db, "Wizard", "Knight", START), [])
        self.assertEqual(recall(self.db, "Wizard", START), [])  # The weather is not also listed as a memory.
        self.assertIn("Dark clouds were gathering", [row["text"] for row in mindmap.everything(self.db)["news"]])
        sim.set_auto(self.db, False)
        self.db.commit()
        sim.advance(self.db, START+120)
        self.assertEqual(news(self.db, "Wizard", "Cleric", START+120), {})

    def test_old_clouds_are_no_news_of_new_ones(self):
        self.storm()
        end, = self.db.execute("SELECT minute FROM events WHERE kind='clear'").fetchone()
        sim.advance(self.db, end)
        self.put(Wizard="library")
        self.trigger()
        self.assertIsNone(self.knows("Wizard"))
        self.assertEqual(news(self.db, "Wizard", "Cleric", end), {})

    def test_forced_back(self):
        self.put(Ranger="camp")
        with self.db as db:
            sim.start(db, "train", "Knight")
            sim.start(db, "gather", "Ranger")
            sim.start(db, "study", "Cleric")
            db.execute("UPDATE events SET minute=minute+60")
            db.execute("UPDATE events SET event_id=kind||':'||actor||':'||?", (START+60,))
            food = sim.food.stock(db)
        before = {n: self.attrs(n) for n in NAMES}
        self.storm()
        for name in ("Knight", "Ranger"):
            self.assertEqual(self.attrs(name)["location"], "camp")
            self.assertIsNone(sim.current(self.db, name))
            self.assertLess(self.attrs(name)["mood"], before[name]["mood"])
        # An hour of training costs 10 fatigue and the walk home 5.
        self.assertEqual(self.attrs("Knight")["fatigue"], before["Knight"]["fatigue"]+15)
        self.assertEqual(sim.food.stock(self.db), food + 1)
        self.assertEqual(sim.current(self.db, "Cleric").kind, "study")
        self.assertEqual(self.attrs("Cleric")["fatigue"], before["Cleric"]["fatigue"])
        self.assertTrue(self.db.execute("SELECT 1 FROM journal WHERE note LIKE '%Knight stopped train early%soaked%'").fetchone())

    def test_help_carries_on_at_camp(self):
        self.put(Wizard="training ground", Knight="training ground")
        self.trigger()
        sim.advance(self.db, START+110)
        with self.db as db:
            change(db, "Knight", health=40, pain=50)
            sim.lend(db, "tend", "Wizard", "Knight")
            sim.lend(db, "tended", "Knight", "Wizard")
        sim.advance(self.db, START+140)
        self.assertGreater(self.attrs("Knight")["health"], 40)
        self.assertEqual(self.db.execute("SELECT place FROM observations WHERE observer='Knight' AND kind='aided'").fetchone(), ("camp",))

    def test_closed_places(self):
        self.storm()
        offered = agent.options(self.db, "Wizard")
        self.assertFalse([k for k, (_, _, place) in offered.items() if place in weather.CLOSED])
        self.assertIn("study@library", offered)
        self.assertIn("train: the storm has closed the training ground", agent.impossible(self.db, "Wizard"))
        self.assertIn("gather: the storm has closed the forest", agent.impossible(self.db, "Wizard"))
        self.assertIn("A storm is raging", " ".join(context(self.db, "Wizard")["Situation"]))
        for kind in ("train", "gather"):
            with self.assertRaises(ValueError), self.db:
                sim.start(self.db, kind, "Wizard")

    def test_walking_soaks_and_the_length_is_not_known(self):
        self.storm()
        before = self.attrs("Wizard")
        with self.db:
            sim.start(self.db, "study", "Wizard")
        after = self.attrs("Wizard")
        self.assertEqual((after["fatigue"], after["mood"]), (before["fatigue"]+5, before["mood"]-5))
        self.assertNotRegex(json.dumps(context(self.db, "Wizard")), "hours? left|until \\d")

    def test_reconsidering(self):
        self.put(auto=True, Wizard="library")
        with self.db:
            sim.start(self.db, "study", "Wizard")
            self.db.execute("UPDATE events SET minute=minute+120")
        self.trigger()
        self.assertIsNone(reviews.pending_reason(self.db, "Wizard"))
        sim.advance(self.db, START+120)
        self.assertEqual(reviews.pending_reason(self.db, "Wizard")["fact"], "A storm just broke.")

    def copy(self, db):
        """Carry on in a new connection, as after a restart."""
        fresh = sqlite3.connect(":memory:")
        self.addCleanup(fresh.close)
        fresh.deserialize(db.serialize())
        return fresh

    def save(self, seed="7", random=False):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"save.db"
            world.init(path)
            with closing(sqlite3.connect(path)) as disk:
                db = self.copy(disk)
        with db:
            db.execute("UPDATE meta SET value=? WHERE key='seed'", (seed,))
            happenings.set_random(db, random)
            sim.set_auto(db, True)
        return db

    def test_same_result_in_small_steps_and_after_restarts(self):
        for seed in ("1", "2", "3"):
            whole = self.save(seed)
            sim.advance(whole, 600)
            with whole:
                happenings.trigger(whole, "storm")
            steps = self.copy(whole)
            sim.advance(whole, 3*1440)
            for minute in range(600, 3*1440, 37):
                sim.advance(steps, minute)
                if minute % 5 == 0:
                    steps = self.copy(steps)
            sim.advance(steps, 3*1440)
            self.assertEqual(dump(whole), dump(steps))
            self.assertTrue(whole.execute("SELECT 1 FROM events WHERE kind='clear' AND done=1").fetchone())

    def test_a_failed_storm_changes_nothing(self):
        self.put(auto=True, Knight="camp")
        with self.db:
            sim.start(self.db, "train", "Knight")
            self.db.execute("UPDATE events SET minute=minute+60")
        self.trigger()

        class Broken(Exception):
            pass

        def mind(db, actor):
            raise Broken
        sim.advance(self.db, START+119)
        before = dump(self.db)
        with self.assertRaises(Broken):
            sim.advance(self.db, START+120, mind)
        self.assertEqual(dump(self.db)[0], before[0])
        self.assertEqual(weather.now(self.db)["phase"], "clouds")
        sim.advance(self.db, START+120)
        self.assertEqual(weather.now(self.db)["phase"], "storm")

    def test_random_events(self):
        off, on = self.save(), self.save(random=True)
        sim.advance(off, 10*1440)
        sim.advance(on, 40*1440)
        count = "SELECT count(*) FROM events WHERE kind='storm'"
        self.assertEqual(off.execute(count).fetchone(), (0,))
        self.assertTrue(2 <= on.execute(count).fetchone()[0] <= 12)
        for a in (json.loads(p) for p, in on.execute("SELECT profile FROM characters")):
            self.assertLess(a["hunger"], 90)
            self.assertGreater(a["health"], 50)
        with on:
            happenings.set_random(on, False)
        self.assertFalse(on.execute("SELECT 1 FROM events WHERE kind='clouds' AND done=0").fetchone())


if __name__ == "__main__":
    unittest.main()
