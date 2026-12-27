from dataclasses import replace
from pathlib import Path
import sqlite3
import tempfile
import unittest

import world
from simulation.events import Event
from simulation.scheduler import Scheduler


class SchedulerTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "save.db"
        world.init(self.path)
        self.open_db()
        self.event = Event("z", 5, "rest", "Wizard", "camp", "Knight")

    def open_db(self):
        self.db = sqlite3.connect(self.path)
        self.addCleanup(self.db.close)
        self.queue = Scheduler(self.db)

    def test_order_and_reload(self):
        early = replace(self.event, event_id="early", minute=0, target=None)
        tie = replace(self.event, event_id="a")
        for event in (self.event, tie, early):
            self.queue.schedule(event)
        self.db.commit()
        self.assertEqual(self.queue.due(4), (early,))
        expected = (early, self.event, tie)
        self.assertEqual(self.queue.due(5), expected)
        self.assertEqual(self.queue.due(5), expected)
        self.assertEqual(self.db.total_changes, 3)
        self.db.close()
        self.open_db()
        self.assertEqual(self.queue.due(5), expected)

    def test_reschedule(self):
        self.queue.schedule(self.event)
        self.queue.schedule(self.event)
        for field, value in dict(minute=6, kind="help", actor="Knight",
                                 location="road", target=None).items():
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.queue.schedule(replace(self.event, **{field: value}))
        self.assertEqual(self.db.total_changes, 1)
        self.assertEqual(self.queue.due(6), (self.event,))

    def test_invalid_minutes(self):
        for minute in (-1, True, False, 1.0, "1", None):
            with self.subTest(minute=minute), self.assertRaises(ValueError):
                self.queue.schedule(replace(self.event, minute=minute))
        self.assertEqual(self.db.total_changes, 0)

    def test_done(self):
        self.queue.schedule(self.event)
        self.db.execute("UPDATE events SET done=1")
        self.assertEqual(self.queue.due(5), ())
        self.queue.schedule(self.event)
        with self.assertRaises(ValueError):
            self.queue.schedule(replace(self.event, minute=6))
        self.assertEqual(self.queue.due(6), ())
        self.assertEqual(self.db.total_changes, 2)

    def test_rollback(self):
        self.queue.schedule(self.event)
        self.assertEqual(self.queue.due(5), (self.event,))
        self.db.rollback()
        self.assertEqual(self.queue.due(5), ())

    def test_upgrade(self):
        def snapshot():
            return [self.db.execute(f"SELECT * FROM {table} ORDER BY rowid").fetchall()
                    for table in ("characters", "relations", "journal")]

        self.db.execute("DROP TABLE events")
        self.db.execute("INSERT INTO journal(actor, target, note) VALUES ('Wizard','Knight','rest')")
        self.db.commit()
        before = snapshot()
        world.init(self.path)
        self.assertEqual(snapshot(), before)
        self.queue.schedule(self.event)
        self.assertEqual(self.queue.due(5), (self.event,))
