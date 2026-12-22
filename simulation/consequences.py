"""Commit completed actions at a single boundary with persistent world state."""
from sqlite3 import Connection

from actions.base import Action
from .events import Event


def apply_once(db: Connection, event: Event, action: Action) -> bool:
    """Commit effects, progress and journal together. Return False for a replayed ID."""
    raise NotImplementedError
