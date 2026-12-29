"""Things that happen to the whole camp. They wait in the event queue like activities do, under the name "world"."""
import hashlib
import json

from actions import weather
from . import reviews
from .clock import Clock
from .consequences import current, finish
from .events import Event
from .perception import asleep, move, notice, perspective

WORLD = "world"
KINDS = ("clouds", "storm", "clear")
DAWN = 6 * 60
RARE = 7  # With random events on, one day in this many brings a storm.


def roll(db, *key):
    """The same save always gets the same luck."""
    seed, = db.execute("SELECT value FROM meta WHERE key='seed'").fetchone()
    return int(hashlib.sha256(json.dumps([seed, WORLD, *key]).encode()).hexdigest(), 16)


def random_events(db):
    return db.execute("SELECT 1 FROM meta WHERE key='events' AND value='1'").fetchone() is not None


def set_random(db, on):
    db.execute("INSERT OR REPLACE INTO meta VALUES ('events',?)", (str(int(on)),))
    if not on:
        db.execute("UPDATE events SET done=1 WHERE actor=? AND kind='clouds' AND done=0", (WORLD,))


def queue(db, kind, minute):
    Clock(db).queue.schedule(Event(f"{kind}:{minute}", minute, kind, WORLD, "camp"))


def daily(db, minute):
    """At dawn, decide whether clouds will gather at some point that day."""
    if minute % 1440 != DAWN or not random_events(db) or weather.now(db):
        return
    if roll(db, "storm", minute) % RARE == 0:
        queue(db, "clouds", minute + 1 + roll(db, "hour", minute) % (12*60))


def trigger(db, kind):
    """Start something now, at the player's request."""
    if kind != "storm":
        raise ValueError("Unknown event.")
    if weather.now(db):
        raise ValueError("A storm is already here or on its way.")
    db.execute("UPDATE events SET done=1 WHERE actor=? AND done=0", (WORLD,))
    clouds(db, Clock(db).minute)


def people(db):
    return [name for name, in db.execute("SELECT name FROM characters ORDER BY rowid")]


def journal(db, minute, text):
    db.execute("INSERT INTO journal(actor,target,note) VALUES (NULL,NULL,?)",
               (f"Day {minute//1440+1} {minute//60%24:02d}:{minute%60:02d} · {text}",))


def change(db, phase, minute):
    db.execute("INSERT OR REPLACE INTO meta VALUES ('weather',?)",
               (json.dumps(dict(phase=phase, id=f"weather:{minute}", since=minute)),))


def tell_all(db, kind, fact):
    for name in people(db):
        if not asleep(db, name):
            reviews.schedule(db, name, kind, name, fact)


def clouds(db, minute):
    change(db, "clouds", minute)
    queue(db, "storm", minute + weather.WARNING)
    journal(db, minute, "Dark clouds gathered over camp.")
    for name in people(db):
        if notice(db, name):
            reviews.schedule(db, name, "clouds", name, "You see dark clouds gathering.")


def storm(db, minute):
    """Send everyone out in the open back to camp. Return those who must choose again."""
    change(db, "storm", minute)
    queue(db, "clear", minute + weather.SHORTEST + roll(db, "length", minute) % (weather.LONGEST-weather.SHORTEST+1))
    journal(db, minute, "A storm broke. The forest and the training ground are closed.")
    caught = []
    for name in people(db):
        view = perspective(db, name)
        if view.location not in weather.CLOSED:
            continue
        if busy := current(db, name):
            finish(db, busy, minute, f"stopped {busy.kind} early and came back to camp soaked · the storm broke")
            caught.append(name)
        move(db, perspective(db, name), Event(f"storm:{minute}:{name}", minute, "storm", name, "camp"))
        # Whoever was helping, being helped or standing idle there carries on at camp.
        db.execute("UPDATE events SET location='camp' WHERE actor=? AND done=0", (name,))
    tell_all(db, "storm", "A storm just broke.")
    return caught


def clear(db, minute):
    db.execute("DELETE FROM meta WHERE key='weather'")
    journal(db, minute, "The storm passed.")
    tell_all(db, "cleared", "The storm has passed.")


def happen(db, event):
    """Apply one world event. Return the NPCs it left with nothing to do."""
    db.execute("UPDATE events SET done=1 WHERE event_id=?", (event.event_id,))
    return dict(clouds=clouds, storm=storm, clear=clear)[event.kind](db, event.minute) or ()
