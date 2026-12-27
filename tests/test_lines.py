import json
import tempfile
import unittest
from pathlib import Path
import sqlite3
from contextlib import closing

import world
from motivation.utility import Score
from simulation import activities
from simulation.lines import line


class Lines(unittest.TestCase):
    def test_variants(self):
        for name in world.PROFILES:
            for kind in ("rest", "study", "train", "idle"):
                causes = [None, "impulse", "feelings", "avoid", "join"]
                causes += ["tired"] if kind == "rest" else ["interest", "personality"]
                for cause in ([None] if kind == "idle" else causes):
                    variants = {line(name, kind, cause, str(i)) for i in range(64)}
                    self.assertGreaterEqual(len(variants), 2)
                    for value in variants:
                        self.assertLessEqual(len(value.split()), 8, value)
                        if cause != "tired":
                            self.assertNotRegex(value.lower(), r"\b(tired|weary|exhausted|spent|depleted|worn)\b")

    def test_causes(self):
        for kind, parts, other, expected in [
            ("rest", dict(feelings=3), 20, "impulse"),
            ("train", dict(feelings=4), 21, "impulse"),
            ("rest", dict(feelings=3), 19, "feelings"),
            ("rest", dict(feelings=2), 19, "tired"),
            ("study", dict(personality=5, interest=4), 19, "personality"),
            ("train", dict(personality=5, interest=5), 19, "interest"),
            ("study", dict(interest=6), 19, "interest"),
            ("train", dict(company=4), 18, "join"),
        ]:
            scores = [Score(kind, 20, parts), Score("other", other, {})]
            self.assertEqual(activities.choice_cause(scores, kind), expected)
        scores = [Score("train", 20, {}), Score("study", 15, dict(company=-9))]
        self.assertEqual(activities.choice_cause(scores, "train"), "avoid")

    def test_overview(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "save.db"
            world.init(path)
            with closing(sqlite3.connect(path)) as db, db:
                def wizard():
                    return activities.overview(db)["characters"][0]["line"]

                self.assertTrue(wizard())
                event = activities.start(db, "study", "Wizard")
                neutral = line("Wizard", "study", None, event.event_id)
                self.assertEqual(wizard(), neutral)
                choice = dict(event_id=event.event_id, reason="study")
                for cause in (None, "interest", "impulse"):
                    if cause:
                        choice["cause"] = cause
                    db.execute("INSERT OR REPLACE INTO meta VALUES ('choice:Wizard',?)", (json.dumps(choice),))
                    self.assertEqual(wizard(), line("Wizard", "study", cause, event.event_id))
                db.commit()
                before = wizard()
                db.commit()
                activities.advance(db, 30)
                self.assertEqual(wizard(), before)
