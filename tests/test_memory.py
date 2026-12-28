import sqlite3
import tempfile
import unittest
from pathlib import Path

import world
from simulation.activities import advance, scores_for, set_auto, start
from simulation.events import Event
from simulation.memory import DAY, impressions, memory_text, recall, strength, warmth
from simulation.perception import perspective, record


class Memory(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(tempfile.TemporaryDirectory())) / "save.db"
        world.init(self.path)
        self.db = sqlite3.connect(self.path)
        self.addCleanup(self.db.close)
        with self.db:
            self.db.execute("UPDATE characters SET profile=json_set(profile,'$.fatigue',65) WHERE name='Wizard'")

    def episode(self, kind, a="Wizard", b="Knight"):
        record(self.db, Event(str(self.db.total_changes), 0, kind, a, "camp", b))

    def test_decay(self):
        self.assertEqual(strength("help", 3*DAY, "self"), 15)
        self.assertEqual(strength("betrayed", 300*DAY, "self"), 54)
        self.assertEqual(strength("rescued", 0, "told:Ranger"), 54)
        self.assertEqual(strength("rescued", 0, "seen"), 72)
        self.episode("together")
        self.episode("betrayed")
        self.episode("help")
        self.episode("help")
        items = recall(self.db, "Wizard", 3*DAY)
        self.assertEqual([e.kind for e in items], ["betrayed", "help"])
        self.assertTrue(memory_text("Wizard", items[1]).startswith("You vaguely remember that "))

    def test_pattern(self):
        self.episode("betrayed", "Knight", "Wizard")
        for _ in range(2):
            self.episode("betrayed")
        self.assertFalse(impressions(self.db, "Wizard", 0))
        self.episode("betrayed")
        self.assertEqual(impressions(self.db, "Wizard", 0), {"Knight": "Knight keeps betraying you."})
        self.assertFalse(impressions(self.db, "Wizard", 31*DAY))

    def test_routine(self):
        for _ in range(8):
            self.episode("together")
        for _ in range(7):
            self.episode("together", b="Cleric")
        self.assertEqual(warmth(self.db, "Wizard", 0), dict(Knight=0, Cleric=0))
        self.assertFalse(impressions(self.db, "Wizard", 0))
        for _ in range(2):
            self.episode("together")
        self.assertEqual(impressions(self.db, "Wizard", 0),
                         {"Knight": "You spend more time with Knight than with anyone else."})

    def test_finish(self):
        with self.db:
            self.db.execute("UPDATE relations SET bond=json_set(bond,'$.trust',30) WHERE target='Cleric'")
            event = start(self.db, "rest", "Wizard", "camp")
        advance(self.db, event.minute)
        rows = self.db.execute("SELECT observer,other FROM observations WHERE kind='together' AND subject=observer")
        self.assertCountEqual(rows, [("Wizard", "Knight"), ("Knight", "Wizard"),
                                     ("Wizard", "Ranger"), ("Ranger", "Wizard"), ("Cleric", "Wizard")])

    def test_leave(self):
        self.db.execute("UPDATE characters SET profile=json_set(profile,'$.fatigue',0) WHERE name='Wizard'")
        with self.db:
            self.db.execute("UPDATE relations SET bond=json_set(bond,'$.resentment',100) WHERE source='Wizard' AND target='Knight'")
            start(self.db, "study", "Wizard")
            start(self.db, "study", "Cleric")
            self.db.execute("UPDATE meta SET value='1' WHERE key='autonomous'")
            start(self.db, "study", "Knight")
        advance(self.db, 10)
        rows = self.db.execute("SELECT observer,source FROM observations WHERE kind='avoided'")
        self.assertEqual(dict(rows), dict(Wizard="self", Knight="self", Cleric="seen"))
        self.assertFalse(self.db.execute("SELECT 1 FROM observations WHERE kind='together'").fetchone())
        self.assertEqual(warmth(self.db, "Knight", 10)["Wizard"], -1)

    def test_company(self):
        self.episode("help")
        def company():
            view = perspective(self.db, "Wizard")
            return next(s.parts.get("company", 0) for s in scores_for(self.db, view) if s.kind == "rest")
        self.assertEqual(company(), 2)
        self.db.execute("UPDATE meta SET value='14400' WHERE key='minute'")
        self.assertEqual(company(), 0)

    def test_apology(self):
        change = dict(actor="Wizard", target="Knight", kind="repair", revision=0)
        world.snapshot(self.path, change)
        self.assertFalse(recall(self.db, "Wizard", 0))

    def test_slicing(self):
        with self.db:
            set_auto(self.db, True)
        copy = sqlite3.connect(":memory:")
        self.addCleanup(copy.close)
        self.db.backup(copy)
        advance(self.db, 360)
        for minute in (9, 60, 122, 250, 360):
            advance(copy, minute)
        for table, in self.db.execute("SELECT name FROM sqlite_master WHERE type='table'"):
            fields = "id,actor,target,note" if table == "journal" else "*"
            query = f"SELECT {fields} FROM {table} ORDER BY rowid"
            self.assertEqual(list(copy.execute(query)), list(self.db.execute(query)))
