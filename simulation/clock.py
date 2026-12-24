"""Use elapsed game minutes so saved runs are independent of wall-clock speed."""
import sqlite3

from .events import Event
from .scheduler import Scheduler

PHYSICAL_INTERVAL = 10
MOTIVATION_INTERVAL = 30


class Clock:
    def __init__(self, db: sqlite3.Connection):
        self.db = db
        self.queue = Scheduler(db)

    @property
    def minute(self) -> int:
        return int(self.db.execute("SELECT value FROM meta WHERE key='minute'").fetchone()[0])

    def advance_to(self, target: int) -> tuple[Event, ...]:
        """Stop at the first pending event or the requested minute."""
        current = self.minute
        if type(target) is not int or target < current:
            raise ValueError("target must be an integer at or after the current minute")
        pending = self.queue.due(min(target, 2**63 - 1))
        stop = max(current, pending[0].minute) if pending else target
        if stop > current:
            self.db.execute("UPDATE meta SET value=? WHERE key='minute'", (str(stop),))
        return tuple(event for event in pending if event.minute <= stop)
