import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import world
from simulation import compare
from simulation.activities import advance, set_auto


class Compare(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "save.db"
        world.init(self.path, world.START)
        db = sqlite3.connect(self.path)
        with db:
            # A new save has luck of its own.
            db.execute("UPDATE meta SET value='1' WHERE key='seed'")
            set_auto(db, True)
        advance(db, world.START+180)
        db.close()

    def test_one_event_and_the_save_stays_as_it_was(self):
        before = self.path.read_bytes()
        result = compare.compare(self.path, {"event": "quarrel"}, 1)
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(result["ended"]-result["begun"], 1440)
        self.assertFalse([e for e in result["only"][0] if "slapped" in e["fact"]])
        self.assertTrue([e for e in result["only"][1] if "slapped" in e["fact"]])
        self.assertTrue(result["splits"])
        for split in result["splits"]:
            self.assertEqual(split["minute"], min(s["minute"] for s in split["sides"] if s))
        self.assertEqual(result, compare.compare(self.path, {"event": "quarrel"}, 1))

    def test_without_a_difference_nothing_differs(self):
        with patch.object(compare, "alter"):
            result = compare.compare(self.path, {"event": "storm"}, 3)
        self.assertEqual((result["splits"], result["only"]), ([], [[], []]))
        self.assertTrue(all(a == b for a, b in (row["values"] for row in result["rows"])))

    def test_a_run_matches_the_save_played_on(self):
        source = sqlite3.connect(self.path)
        self.addCleanup(source.close)
        run = compare.copy(source)
        self.addCleanup(run.close)
        compare.run(run, 1)
        advance(source, world.START+180+1440)
        for table in ("events", "observations", "characters", "relations"):
            self.assertEqual(*(db.execute(f"SELECT * FROM {table}").fetchall() for db in (run, source)))

    def test_a_trait_shows_in_the_scores(self):
        result = compare.compare(self.path, dict(actor="Wizard", trait="sociability", value=100), 3)
        first = next(s for s in result["splits"] if s["actor"] == "Wizard")
        self.assertNotEqual(first["sides"][0], first["sides"][1])
        self.assertTrue(any(s and s["why"] and s["why"]["chose"] and s["why"]["scores"] for s in first["sides"]))
        with self.assertRaisesRegex(ValueError, "is already"):
            compare.compare(self.path, dict(actor="Wizard", trait="hunger", value=self.value("hunger")), 1)

    def value(self, trait):
        db = sqlite3.connect(self.path)
        try:
            return world.load(db).nodes["Wizard"][trait]
        finally:
            db.close()

    def test_npcs_choose_in_both_even_if_it_is_off(self):
        db = sqlite3.connect(self.path)
        with db:
            set_auto(db, False)
        result = compare.compare(self.path, {"event": "storm"}, 1)
        self.assertFalse(result["was_on"])
        self.assertTrue(any(row["what"].startswith("hours") and min(row["values"]) > 0 for row in result["rows"]))
        self.assertEqual(db.execute("SELECT value FROM meta WHERE key='autonomous'").fetchone(), ("0",))
        db.close()

    def test_repeating_with_other_dice(self):
        with patch.object(compare, "ROLLS", 3):
            result = compare.compare(self.path, {"event": "storm"}, 1, True)
        self.assertEqual(result["pairs"], 3)
        self.assertLessEqual(len(result["steady"]), result["measured"])

    def test_steady_means_every_pair_agrees(self):
        key, other = ("Wizard", "mood"), ("Knight", "mood")
        pairs = [[{key: 50, other: 50}, {key: 40, other: 40}], [{key: 60, other: 50}, {key: 55, other: 51}]]
        self.assertEqual(compare.steady(pairs), [dict(who="Wizard", what="mood", values=[55.0, 47.5])])

    def test_bad_requests(self):
        for change, days, rolls in (({"event": "flood"}, 1, False), ({"event": "storm"}, 2, False), ({"event": "storm"}, True, False), ({"event": "storm"}, 14, True),
                                    ({"event": ["storm"]}, 1, False), ({}, 1, False), ("storm", 1, False), ({"event": "storm"}, 1, 1),
                                    (dict(actor="Bard", trait="mood", value=1), 1, False), (dict(actor=[], trait=[], value=1), 1, False), (dict(actor="Wizard", trait="mood", value=101), 1, False)):
            with self.assertRaises(ValueError):
                compare.compare(self.path, change, days, rolls)
