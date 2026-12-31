import sqlite3
import unittest
from unittest.mock import patch

import world
from actions import studying, training
from motivation.utility import Score, choose, score
from simulation import activities as sim
from simulation.events import Perspective


class Choices(unittest.TestCase):
    def setUp(self):
        import tempfile
        from pathlib import Path
        folder = self.enterContext(tempfile.TemporaryDirectory())
        path = Path(folder) / "save.db"
        world.init(path)
        self.db = sqlite3.connect(path)
        self.addCleanup(self.db.close)
        self.db.execute("UPDATE meta SET value='fixed' WHERE key='seed'")
        self.db.commit()

    def test_parts(self):
        attrs = dict(world.load(self.db).nodes["Wizard"])
        attrs.update(curiosity=100, knowledge=80, caution=90, compassion=60,
                     confidence=50, fatigue=20, combat=40, courage=0, duty=0, pride=0, energy=100)
        view = Perspective("Wizard", 0, "camp", attrs, {})
        study = studying.propose(view)[0]
        train = training.propose(view)[0]
        self.assertEqual(score(view, study, ("study", "study")).parts,
                         dict(interest=45, personality=33, growth=5, night=-12, cost=-2, repeat=-10))
        def winner():
            return choose([score(view, a, ()) for a in (study, train)], "s", "Wizard", 0)[0]
        self.assertEqual(winner(), "study")
        attrs.update(caution=0, compassion=0, pride=100, duty=100)
        self.assertEqual(winner(), "train")
        attrs.update(fatigue=100, sleepiness=0, stress=0, pain=0)
        self.assertEqual(sim.scores_for(self.db, view), [
            Score("sleep", 67, dict(tired=20, drive=-8, night=55)), Score("rest", 70, {"need": 70}), Score("drink potion", 0, {})])

    def test_close(self):
        scores = [Score("study", 20, {}), Score("train", 15, {}), Score("rest", 14, {})]
        self.assertEqual(choose(scores[2:], "s", "A", 0), (None, {}))
        result = choose(scores, "s", "A", 0)
        self.assertEqual(result, choose(scores[::-1], "s", "A", 0))
        self.assertEqual(set(result[1]), {"study", "train"})
        self.assertEqual(choose([Score("rest", 21, {}), scores[1]], "s", "A", 0), ("rest", {}))

    def test_toggle(self):
        db = self.db
        self.assertFalse(sim.overview(db)["autonomous"])
        with db:
            sim.start(db, "study", "Wizard")
        self.assertEqual(len(sim.advance(db, 120)), 1)
        self.assertIsNone(sim.overview(db)["next"])
        with db:
            sim.set_auto(db, True)
        state = sim.overview(db)
        self.assertTrue(any(c["reason"] for c in state["characters"]))
        with db:
            sim.set_auto(db, False)
        self.assertTrue(sim.advance(db, 600))
        self.assertFalse(db.execute("SELECT 1 FROM events WHERE done=0").fetchone())

    def test_idle(self):
        db = self.db
        with db, patch("simulation.activities.choose", return_value=(None, {})):
            sim.set_auto(db, True)
            self.assertIsNone(sim.overview(db)["next"])
            sim.start(db, "study", "Wizard")
            self.assertEqual(db.execute("SELECT done FROM events WHERE event_id='idle:Wizard:0'").fetchone(), (1,))
            sim.set_auto(db, False)
        self.assertEqual(len(sim.advance(db, 120)), 1)

    def test_restart(self):
        db = self.db
        with db:
            sim.set_auto(db, True)
        before = sim.overview(db)
        copy = sqlite3.connect(":memory:")
        self.addCleanup(copy.close)
        db.backup(copy)
        with patch("simulation.activities.choose", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                sim.advance(db, 480)
        self.assertEqual(sim.overview(db), before)
        single = sim.advance(db, 480)
        sliced = tuple(e for t in range(30, 481, 30) for e in sim.advance(copy, t))
        self.assertEqual(single, sliced)
        self.assertEqual(sim.overview(db), sim.overview(copy))
