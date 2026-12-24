"""Schedule activities and reviews in stable order across save and reload."""
from dataclasses import astuple
import sqlite3

from .events import Event


class Scheduler:
    def __init__(self, db: sqlite3.Connection):
        self.db = db

    def schedule(self, event: Event) -> None:
        """Queue one event by ID and persist its tie-breaking sequence."""
        if type(event.minute) is not int or event.minute < 0:
            raise ValueError("minute must be a nonnegative integer")
        row = self.db.execute("""
            SELECT event_id, minute, kind, actor, location, target FROM events WHERE event_id=?
        """, (event.event_id,)).fetchone()
        if row is None:
            self.db.execute("""
                INSERT INTO events(event_id, minute, kind, actor, location, target)
                VALUES (?, ?, ?, ?, ?, ?)
            """, astuple(event))
        elif Event(*row) != event:
            raise ValueError(f"conflicting event ID: {event.event_id}")

    def due(self, minute: int) -> tuple[Event, ...]:
        """Read pending events through this minute in time and sequence order."""
        rows = self.db.execute("""
            SELECT event_id, minute, kind, actor, location, target FROM events
            WHERE done=0 AND minute<=? ORDER BY minute, seq
        """, (minute,))
        return tuple(Event(*row) for row in rows)
