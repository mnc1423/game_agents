import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

import world
from simulation.activities import advance, choose_next, overview, set_auto, start


class Leaving(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        path = Path(folder) / "save.db"
        world.init(path)
        self.db = sqlite3.connect(path)
        self.addCleanup(self.db.close)
        self.db.execute("UPDATE relations SET bond=json_set(bond,'$.trust',50,'$.friendship',50,'$.resentment',0)")
        self.db.execute("UPDATE characters SET profile=json_set(profile,'$.fatigue',65) WHERE name='Wizard'")
        self.db.execute("UPDATE characters SET profile=json_set(profile,'$.coins',24)")

    def regard(self, value):
        self.db.execute("""
            UPDATE relations SET bond=json_set(bond,'$.trust',0,'$.friendship',?,'$.resentment',50)
            WHERE source='Wizard' AND target='Knight'
        """, (value+200,))

    def cause(self):
        return json.loads(self.db.execute("SELECT value FROM meta WHERE key='choice:Wizard'").fetchone()[0])["cause"]

    def test_rest(self):
        choose_next(self.db, "Wizard")
        self.assertEqual(overview(self.db)["characters"][0]["location"], "camp")

    def test_avoid(self):
        self.regard(-200)
        choose_next(self.db, "Wizard")
        wizard = overview(self.db)["characters"][0]
        self.assertEqual(wizard["location"], "inn")
        self.assertTrue(wizard["reason"].startswith("rest at the inn · "))
        self.assertEqual(self.cause(), "avoid")

    def arrival(self, value=-200, auto=True):
        with self.db:
            self.regard(value)
            self.db.execute("UPDATE characters SET profile=json_set(profile,'$.fatigue',0) WHERE name='Wizard'")
            start(self.db, "study", "Wizard")
            self.db.execute("UPDATE meta SET value=? WHERE key='autonomous'", (str(int(auto)),))
            start(self.db, "study", "Knight")

    def pending(self):
        return self.db.execute("SELECT actor FROM events WHERE kind='react' AND done=0").fetchall()

    def test_leave(self):
        self.arrival()
        self.assertEqual(self.pending(), [("Wizard",)])
        self.assertEqual(overview(self.db)["next"], 120)
        advance(self.db, 9)
        self.assertEqual(overview(self.db)["characters"][0]["location"], "library")
        self.assertEqual(advance(self.db, 10), ())
        wizard = overview(self.db)["characters"][0]
        self.assertEqual(wizard["fatigue"], 1)
        # Luck decides where to, between places that are about as good. Knight is not there.
        self.assertIn(wizard["location"], ("training ground", "inn", "camp"))
        self.assertEqual(self.cause(), "avoid")
        self.assertIn("Day 1 00:10 · Wizard left the library early · avoiding Knight · fatigue +1, energy -1",
                      overview(self.db)["journal"])
        advance(self.db, 120)
        self.assertEqual(overview(self.db)["characters"][0]["fatigue"], 1)

    def test_margin(self):
        self.arrival(-60)
        self.assertTrue(self.pending())
        advance(self.db, 10)
        self.assertEqual(overview(self.db)["characters"][0]["location"], "library")

    def test_no_review(self):
        for value, auto in [(-200, False), (-59, True), (0, True)]:
            with self.subTest(value=value):
                self.regard(value)
                self.db.execute("UPDATE meta SET value=? WHERE key='autonomous'", (str(int(auto)),))
                start(self.db, "study", "Wizard")
                start(self.db, "study", "Knight")
                self.assertFalse(self.pending())
                self.db.rollback()

    def test_toggle(self):
        self.arrival()
        set_auto(self.db, False)
        self.assertFalse(self.pending())

    def test_departed(self):
        self.arrival()
        with self.db:
            self.db.execute("UPDATE characters SET profile=json_set(profile,'$.location','camp') WHERE name='Knight'")
        advance(self.db, 10)
        self.assertEqual(overview(self.db)["characters"][0]["location"], "library")

    def test_slicing(self):
        self.arrival()
        copy = sqlite3.connect(":memory:")
        self.addCleanup(copy.close)
        self.db.backup(copy)
        advance(self.db, 360)
        for minute in (5, 10, 60, 119, 130, 360):
            advance(copy, minute)
        self.assertTrue(copy.execute("SELECT 1 FROM journal WHERE note LIKE '%left the library%'").fetchone())
        for table in ("characters", "relations", "events", "observations", "meta", "journal"):
            fields = "id,actor,target,note" if table == "journal" else "*"
            query = f"SELECT {fields} FROM {table} ORDER BY rowid"
            self.assertEqual(list(copy.execute(query)), list(self.db.execute(query)))
