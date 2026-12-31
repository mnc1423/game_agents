"""What someone has spent the last day on, and what they are bored of because of it."""
from collections import Counter

from actions import boredom, leisure


def bored(db, actor, minute):
    """By activity: how bored they are of it, from 0 to 100, and how many minutes of the last day went into it."""
    spent, since = Counter(), minute-boredom.SPAN
    for event_id, kind, end in db.execute(f"SELECT event_id,kind,minute FROM events WHERE actor=? AND minute>? AND kind IN {boredom.KINDS}", (actor, since)):
        spent[kind] += max(0, min(end, minute) - max(since, int(event_id.rsplit(":", 1)[1])))
    fun = sum(spent[kind] for kind in leisure.KINDS)
    found = {}
    for kind, minutes in spent.items():
        # Any other pastime makes up for as much time as it took.
        level = boredom.level(minutes - fun + (minutes if kind in leisure.KINDS else 0))
        if level >= boredom.FROM:
            found[kind] = dict(level=level, minutes=minutes)
    return found
