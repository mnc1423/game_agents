import sqlite3
import tempfile
import unittest
from pathlib import Path

import world
from simulation.activities import advance, choose_next, overview, start
from simulation.events import Event, Perspective, perceive
from simulation.perception import tell


class Perception(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "save.db"
        world.init(self.path)
        self.db = sqlite3.connect(self.path)
        self.addCleanup(self.db.close)
        with self.db:
            self.db.execute("UPDATE characters SET profile=json_set(profile,'$.coins',24)")

    def test_perceive(self):
        event = Event("journal:1", 5, "rescued", "Wizard", "camp", "Knight")
        def observe(name, place):
            return perceive(event, Perspective(name, 5, place, {}, {}))

        self.assertEqual(observe("Knight", "library").source, "self")
        self.assertEqual(observe("Wizard", "camp").source, "self")
        self.assertEqual(observe("Cleric", "camp").source, "seen")
        self.assertIsNone(observe("Ranger", "library"))

    def test_move(self):
        db = self.db
        start(db, "train", "Ranger")
        start(db, "study", "Knight")
        start(db, "study", "Wizard")
        rows = db.execute("SELECT observer,subject FROM observations WHERE place='library'")
        self.assertCountEqual(list(rows), [("Cleric", "Knight"), ("Cleric", "Wizard"),
                                           ("Knight", "Wizard"), ("Wizard", "Knight")])
        self.assertEqual(overview(db)["characters"][0]["location"], "library")
        db.rollback()
        self.assertEqual(overview(db)["characters"][0]["location"], "camp")
        self.assertEqual(list(db.execute("SELECT * FROM observations")), [])

    def test_absence_corrects_belief(self):
        db = self.db
        start(db, "study", "Knight")
        db.execute("UPDATE characters SET profile=json_set(profile,'$.location','camp') WHERE name='Knight'")
        def believed():
            return db.execute("SELECT place FROM observations WHERE observer='Wizard' AND subject='Knight'").fetchall()
        self.assertEqual(believed(), [("library",)])
        start(db, "study", "Wizard")
        self.assertEqual(believed(), [])
        db.rollback()

    def test_private_and_shared(self):
        db = self.db
        with db:
            start(db, "study", "Knight")
            start(db, "study", "Ranger")
        world.snapshot(self.path, dict(actor="Wizard", target="Knight", kind="betrayed", revision=0))
        rows = db.execute("SELECT observer,id FROM observations WHERE kind='betrayed'")
        ids = dict(rows)
        self.assertEqual(set(ids), {"Wizard", "Knight", "Cleric"})
        with self.assertRaises(ValueError):
            tell(db, "Wizard", "Ranger", ids["Wizard"])
        with self.assertRaises(ValueError):
            tell(db, "Knight", "Ranger", ids["Wizard"])
        tell(db, "Knight", "Ranger", ids["Knight"])
        tell(db, "Ranger", "Knight", db.execute("SELECT max(id) FROM observations").fetchone()[0])
        self.assertEqual(dict(db.execute("SELECT observer,source FROM observations WHERE kind='betrayed'")),
                         dict(Wizard="self", Knight="self", Cleric="seen", Ranger="told:Knight"))
        self.assertEqual(overview(db)["characters"][-1]["memories"], ["Knight told you that Knight betrayed Wizard just now."])
        db.rollback()
        self.assertFalse(overview(db)["characters"][-1]["memories"])

    def test_choice(self):
        db = self.db
        world.snapshot(self.path, dict(actor="Wizard", target="Knight", kind="edit", revision=0,
                       values=dict(resentment=100, curiosity=64, knowledge=64, combat=60,
                                   courage=60, caution=25, compassion=25, pride=10, duty=10)))
        with db:
            start(db, "study", "Knight")
        def choice():
            choose_next(db, "Wizard")
            kind = overview(db)["characters"][0]["activity"]["kind"]
            db.rollback()
            return kind

        self.assertEqual(choice(), "train")
        db.execute("DELETE FROM observations WHERE observer='Wizard'")
        self.assertEqual(choice(), "study")
        advance(db, 240)
        self.assertEqual(choice(), "train")
        advance(db, 241)
        self.assertEqual(choice(), "study")

    def test_slicing(self):
        with self.db:
            start(self.db, "study", "Wizard")
        copy = sqlite3.connect(":memory:")
        self.addCleanup(copy.close)
        self.db.backup(copy)
        advance(self.db, 360)
        for minute in (45, 120, 241, 360):
            advance(copy, minute)
        self.assertEqual(overview(copy), overview(self.db))

    def test_upgrade(self):
        with self.db:
            self.db.execute("UPDATE characters SET profile=json_remove(profile,'$.location') WHERE name='Wizard'")
        before = world.snapshot(self.path)["characters"]["Wizard"]
        world.init(self.path)
        self.assertEqual(world.snapshot(self.path)["characters"]["Wizard"], before | {"location": "camp"})
