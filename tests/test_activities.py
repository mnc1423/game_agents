import sqlite3
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

import world
from actions import resting, studying, training
from characters.attributes import DEFAULTS
from simulation.activities import start, advance
from simulation.clock import Clock
from simulation.consequences import apply_once
from simulation.events import Event, Perspective


class Activities(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "save.db"
        world.init(self.path)
        self.db = sqlite3.connect(self.path)
        self.addCleanup(lambda: self.db.close())

    def state(self):
        return [self.db.execute("SELECT * FROM " + table).fetchall()
                for table in ("characters", "relations", "events", "journal", "meta")]

    def test_activities(self):
        before = world.snapshot(self.path, dict(kind="edit", actor="Wizard", target="Knight",
                                revision=0, values=dict(fatigue=5, energy=99)))
        for kind, duration, changes in [
            ("rest", 60, dict(fatigue=-5, energy=1)),
            ("study", 120, dict(fatigue=10, energy=-10, sleepiness=5, confidence=2, motivation=3)),
            ("train", 120, dict(fatigue=20, energy=-20, pain=3, confidence=4)),
        ]:
            minute = Clock(self.db).minute
            with self.db:
                event = start(self.db, kind, "Wizard")
            self.assertEqual(event, Event(f"{kind}:Wizard:{minute}", minute+duration, kind, "Wizard",
                                          {"study": "library", "train": "training ground", "rest": "camp"}[kind]))
            self.assertEqual(advance(self.db, event.minute), (event,))
            for name, node in before["characters"].items():
                node["hunger"] += duration // 60 * 5
                node["sleepiness"] += duration // 60 * 4
            attrs = before["characters"]["Wizard"]
            attrs["location"] = event.location
            for key, delta in changes.items():
                attrs[key] += delta
            after = world.snapshot(self.path)
            self.assertEqual(after["characters"], before["characters"])
            self.assertEqual(after["edges"], before["edges"])
            self.assertEqual(after["revision"], before["revision"]+1)
            note = f"Day 1 {event.minute//60:02d}:00 · Wizard {kind} · "
            note += ", ".join(f"{key} {delta:+d}" for key, delta in changes.items())
            self.assertEqual(self.db.execute("SELECT actor,target,note FROM journal ORDER BY id DESC").fetchone(),
                             ("Wizard", None, note))
            before = after
        with self.assertRaises(world.StaleState):
            world.snapshot(self.path, dict(kind="edit", actor="Wizard", target="Knight",
                                          revision=1, values=dict(energy=100)))

    def test_boundaries(self):
        def options(module, **values):
            return module.propose(Perspective("Wizard", 0, "camp", DEFAULTS | values, {}))

        self.assertFalse(options(resting))
        self.assertEqual(resting.EFFECTS, dict(fatigue=-8, energy=6, stress=-2, pain=-1, health=2))
        self.assertFalse(options(resting, sleepiness=1))
        for values in (dict(fatigue=1), dict(energy=99)):
            self.assertIs(options(resting, **values)[0].effects, resting.EFFECTS)
        for module, limit in [(studying, dict(health=1, fatigue=69, energy=20)),
                              (training, dict(health=30, fatigue=59, energy=30, pain=49))]:
            self.assertTrue(options(module, **limit))
            for key, value in limit.items():
                step = 1 if key in ("fatigue", "pain") else -1
                self.assertFalse(options(module, **(limit | {key: value+step})))

    def test_restart_and_replay(self):
        results = []
        for restart in (False, True):
            with self.db:
                for kind, actor in [("rest", "Wizard"), ("study", "Nobody"), ("bad", "Wizard")]:
                    with self.assertRaises(ValueError):
                        start(self.db, kind, actor)
                a = start(self.db, "study", "Wizard")
                with self.assertRaises(ValueError):
                    start(self.db, "train", "Wizard")
                b = start(self.db, "train", "Knight")
                with self.assertRaises(ValueError):
                    advance(self.db, 60)
            if restart:
                advance(self.db, 60)
                self.db.close()
                self.db = sqlite3.connect(self.path)
            self.assertEqual(advance(self.db, 180), (a, b))
            self.assertEqual(Clock(self.db).minute, 180)
            saved = self.state()
            self.assertFalse(apply_once(self.db, a))
            self.assertEqual(saved, self.state())
            results.append((saved[:3], [row[:4] for row in saved[3]], saved[4]))
            if not restart:
                self.db.close()
                self.path = self.path.with_name("restart.db")
                world.init(self.path)
                self.db = sqlite3.connect(self.path)
                with self.db:
                    self.db.execute("UPDATE meta SET value=? WHERE key='seed'", (saved[4][0][1],))
        self.assertEqual(*results)

    def test_rollback(self):
        with self.db:
            event = start(self.db, "study", "Wizard")
        saved = self.state()
        with self.assertRaises(ValueError):
            apply_once(self.db, event)
        with self.assertRaises(RuntimeError), self.db:
            Clock(self.db).advance_to(120)
            for invalid in (replace(event, location="away"), replace(event, event_id="missing")):
                with self.assertRaises(ValueError):
                    apply_once(self.db, invalid)
            self.assertTrue(apply_once(self.db, event))
            raise RuntimeError
        self.assertEqual(saved, self.state())

    def test_unknown(self):
        with self.db:
            Clock(self.db).queue.schedule(Event("bad", 90, "review", "Wizard", "camp"))
        saved = self.state()
        with self.assertRaises(ValueError):
            advance(self.db, 200)
        self.assertEqual(saved, self.state())
