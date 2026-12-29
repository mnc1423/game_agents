import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import world
from characters.attributes import DEFAULTS
from characters.layers import LONG, fade, learn, normal
from simulation.activities import advance, choose_next, overview, start


class Layers(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "save.db"
        world.init(self.path)
        self.db = sqlite3.connect(self.path)
        self.addCleanup(self.db.close)

    def wizard(self):
        return world.load(self.db).nodes["Wizard"]

    def change(self, kind, **values):
        revision = world.snapshot(self.path)["revision"]
        return world.snapshot(self.path, dict(actor="Wizard", target="Knight",
                                             revision=revision, kind=kind, values=values))

    def test_recovery(self):
        node = dict(DEFAULTS, optimism=100, courage=0, anger=40, hope=0, mood=100,
                    health=14, trust=15)
        self.assertEqual(normal(node, "hope"), 70)
        self.assertEqual(normal(DEFAULTS, "hope"), 50)
        fade(node, 0, 1440)
        self.assertLess(node["anger"], 5)
        self.assertTrue(0 < node["hope"] < 50)
        for minute in range(1440, 20000, 60):
            fade(node, minute, minute+60)
            self.assertGreaterEqual(node["mood"], 65)
            self.assertLessEqual(node["hope"], 70)
        self.assertEqual((node["mood"], node["hope"], node["confidence"]), (65, 70, 35))
        self.assertEqual((node["health"], node["trust"]), (14, 15))

    def test_slices(self):
        results = []
        for step in (720, 7, 30):
            path = self.path.with_name(str(step))
            world.init(path)
            world.snapshot(path, dict(actor="Wizard", target="Knight", revision=0,
                                      kind="edit", values=dict(anger=80, motivation=90)))
            with sqlite3.connect(path) as db:
                start(db, "study", "Knight")
            db.close()
            world.init(path)
            db = sqlite3.connect(path)
            for minute in range(step, 721, step):
                advance(db, minute)
            advance(db, 720)
            results.append(world.snapshot(path)["characters"])
            db.close()
        self.assertEqual(results, [results[0]]*3)

    def test_rollback(self):
        self.change("betrayed")
        with self.db:
            start(self.db, "train", "Knight")
        with patch("simulation.activities.apply_once", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                advance(self.db, 120)
        self.assertEqual(self.wizard()["anger"], 25)
        advance(self.db, 120)
        self.assertEqual(self.wizard()["anger"], 20)

    def test_learning(self):
        self.change("betrayed")
        self.assertEqual(self.wizard()["caution"], 30)
        self.change("rescued")
        for _ in range(3):
            self.change("betrayed")
        node = self.wizard()
        self.assertEqual((node["caution"], node["forgivingness"], node["core"]["caution"]), (32, 48, 30))
        self.assertEqual(learn(node, "caution", 100), 18)
        self.assertEqual(learn(node, "caution", -100), -40)
        self.change("edit", caution=44)
        self.assertEqual(self.wizard()["core"]["caution"], 44)

    def test_migration(self):
        with self.db:
            self.db.execute("UPDATE characters SET profile=? WHERE name='Wizard'",
                            (json.dumps(dict(caution=17, likes="tea")),))
        world.init(self.path)
        self.assertEqual(set(self.wizard()["core"]), LONG)
        for _ in range(3):
            self.change("failure")
        world.init(self.path)
        node = self.wizard()
        self.assertEqual((node["core"]["caution"], node["caution"], node["harm"], node["likes"]),
                         (17, 19, 0, "tea"))

    def test_gain(self):
        self.change("edit", confidence=75)
        with self.db:
            start(self.db, "train", "Wizard")
        advance(self.db, 120)
        self.assertEqual(self.wizard()["confidence"], 77)

    def test_choice(self):
        with self.db:
            self.db.execute("UPDATE characters SET profile=json_set(profile,'$.coins',24)")
            choose_next(self.db, "Wizard")
            self.assertEqual(overview(self.db)["characters"][0]["activity"]["kind"], "study")
            self.db.rollback()
        self.change("edit", anger=100)
        with self.db:
            choose_next(self.db, "Wizard")
            actor = overview(self.db)["characters"][0]
            self.assertEqual(actor["activity"]["kind"], "train")
            self.assertIn("train 35 (+15 feelings)", actor["reason"])
