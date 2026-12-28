"""Apply saved activities within the caller's transaction."""
import json
from sqlite3 import Connection

from layers import MEDIUM, normal
from actions import resting, studying, training
from .clock import Clock
from .events import Event

ACTIVITIES = {"rest": resting, "study": studying, "train": training}


def apply_once(db: Connection, event: Event) -> bool:
    row = db.execute("""
        SELECT event_id, minute, kind, actor, location, target, done FROM events WHERE event_id=?
    """, (event.event_id,)).fetchone()
    if not row or Event(*row[:6]) != event or (event.kind != "idle" and event.kind not in ACTIVITIES):
        raise ValueError("invalid activity event")
    if event.minute > Clock(db).minute:
        raise ValueError("activity is not due")
    if row[6]:
        return False

    if event.kind == "idle":
        db.execute("UPDATE events SET done=1 WHERE event_id=?", (event.event_id,))
        return True

    finish(db, event, event.minute, event.kind)
    return True


def finish(db, event, end, description):
    started = int(event.event_id.rsplit(":", 1)[1])
    saved = db.execute("SELECT profile FROM characters WHERE name=?", (event.actor,)).fetchone()
    if not saved:
        raise ValueError("unknown actor")
    profile = json.loads(saved[0])
    changes = []
    for key, delta in ACTIVITIES[event.kind].EFFECTS.items():
        old = profile[key]
        if delta > 0 and key in MEDIUM:
            baseline = normal(profile, key)
            if old >= baseline:
                delta = round(delta * (100-old) / (100-baseline)) if baseline < 100 else 0
        if end < event.minute:
            delta = round(delta * (end-started) / (event.minute-started))
        profile[key] = max(0, min(100, old + delta))
        if profile[key] != old:
            changes.append(f"{key} {profile[key]-old:+d}")
    day, minute = divmod(end, 1440)
    note = f"Day {day+1} {minute//60:02d}:{minute%60:02d} · {event.actor} {description}"
    if changes:
        note += " · " + ", ".join(changes)
    db.execute("UPDATE characters SET profile=? WHERE name=?", (json.dumps(profile), event.actor))
    db.execute("INSERT INTO journal(actor,target,note) VALUES (?,NULL,?)", (event.actor, note))
    db.execute("UPDATE events SET done=1, minute=? WHERE event_id=?", (end, event.event_id))
