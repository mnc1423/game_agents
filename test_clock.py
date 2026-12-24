from pathlib import Path
import sqlite3
import tempfile
import unittest

import world
from simulation.clock import Clock
from simulation.events import Event
from simulation.scheduler import Scheduler


class ClockTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "save.db"
        world.init(self.path)
        self.open_db()

    def open_db(self):
        self.db = sqlite3.connect(self.path)
        self.addCleanup(self.db.close)
        self.clock = Clock(self.db)

    def schedule(self, name, minute):
        event = Event(name, minute, "rest", "Wizard", "camp", None)
        Scheduler(self.db).schedule(event)
        return event

    def test_stops_and_unfinished_events(self):
        later = self.schedule("later", 8)
        first = self.schedule("z", 4)
        second = self.schedule("a", 4)
        self.assertEqual(self.clock.advance_to(10), (first, second))
        self.assertEqual(self.clock.minute, 4)
        self.db.execute("UPDATE events SET done=1 WHERE event_id='z'")
        self.assertEqual(self.clock.advance_to(10), (second,))
        self.assertEqual(self.clock.minute, 4)
        self.db.execute("UPDATE events SET done=1 WHERE event_id='a'")
        self.assertEqual(self.clock.advance_to(8), (later,))
        self.assertEqual(self.clock.minute, 8)

    def test_current_and_overdue(self):
        self.clock.advance_to(5)
        now = self.schedule("now", 5)
        self.assertEqual(self.clock.advance_to(5), (now,))
        late = self.schedule("late", 2)
        self.assertEqual(self.clock.advance_to(9), (late, now))
        self.assertEqual(self.clock.minute, 5)

    def test_empty_and_rollback(self):
        self.assertEqual(self.clock.advance_to(12), ())
        self.assertEqual(self.clock.minute, 12)
        self.db.rollback()
        self.assertEqual(self.clock.minute, 0)

    def test_invalid_targets(self):
        self.clock.advance_to(1)
        changes = self.db.total_changes
        for target in (-1, 0, True, False, 2.0, "3", None):
            with self.assertRaises(ValueError):
                self.clock.advance_to(target)
            self.assertEqual(self.clock.minute, 1)
            self.assertEqual(self.db.total_changes, changes)

    def test_reload(self):
        self.schedule("early", 3)
        self.schedule("late", 9)
        self.db.commit()

        def run_until(target):
            stops = []
            while events := self.clock.advance_to(target):
                stops.append((self.clock.minute, events))
                self.db.execute("UPDATE events SET done=1 WHERE minute<=?", (self.clock.minute,))
            return stops

        expected = run_until(12)
        self.db.rollback()
        actual = run_until(6)
        self.db.commit()
        self.db.close()
        self.open_db()
        self.assertEqual(self.clock.minute, 6)
        self.assertEqual(actual + run_until(12), expected)
        self.assertEqual(self.clock.minute, 12)

    def test_upgrade_and_preserve(self):
        self.db.execute("DELETE FROM meta WHERE key='minute'")
        self.db.commit()
        world.init(self.path)
        self.assertEqual(self.clock.minute, 0)
        self.clock.advance_to(7)
        self.db.commit()
        world.init(self.path)
        self.assertEqual(self.clock.minute, 7)
