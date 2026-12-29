"""Things that happen to the whole camp. They wait in the event queue like activities do, under the name "world"."""
import hashlib
import json

from actions import sickness, weather
from . import reviews
from .clock import Clock
from .consequences import current, finish
from .events import Event
from .perception import asleep, move, notice, perspective

WORLD = "world"
DAWN = 6 * 60
# With random events on, one day in this many brings each of these.
STORMS = 7
ILLNESSES = 10


def roll(db, *key):
    """The same save always gets the same luck."""
    seed, = db.execute("SELECT value FROM meta WHERE key='seed'").fetchone()
    return int(hashlib.sha256(json.dumps([seed, WORLD, *key]).encode()).hexdigest(), 16)


def random_events(db):
    return db.execute("SELECT 1 FROM meta WHERE key='events' AND value='1'").fetchone() is not None


def set_random(db, on):
    db.execute("INSERT OR REPLACE INTO meta VALUES ('events',?)", (str(int(on)),))
    if not on:
        db.execute("UPDATE events SET done=1 WHERE actor=? AND kind IN ('clouds','sick') AND done=0", (WORLD,))


def queue(db, kind, minute):
    Clock(db).queue.schedule(Event(f"{kind}:{minute}", minute, kind, WORLD, "camp"))


def daily(db, minute):
    """At dawn, decide whether something will happen at some point that day."""
    if minute % 1440 != DAWN or not random_events(db):
        return
    if not weather.now(db) and roll(db, "storm", minute) % STORMS == 0:
        queue(db, "clouds", minute + 1 + roll(db, "hour", minute) % (12*60))


    if not anyone_sick(db) and roll(db, "illness", minute) % ILLNESSES == 0:
        queue(db, "sick", minute + 1 + roll(db, "onset", minute) % (12*60))


def trigger(db, kind):
    """Start something now, at the player's request."""
    if kind == "sickness":
        if anyone_sick(db):
            raise ValueError("Someone is already sick.")
        if not sick(db, Clock(db).minute):
            raise ValueError("Everyone has just recovered and cannot fall ill again yet.")
        return
    if kind != "storm":
        raise ValueError("Unknown event.")
    if weather.now(db):
        raise ValueError("A storm is already here or on its way.")
    db.execute("UPDATE events SET done=1 WHERE actor=? AND kind='clouds' AND done=0", (WORLD,))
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


def illness(db):
    return {name: (ill, place) for name, ill, place in db.execute("""
        SELECT name,json_extract(profile,'$.illness'),json_extract(profile,'$.location') FROM characters ORDER BY rowid""")}


def anyone_sick(db):
    return any(ill for ill, _ in illness(db).values())


def immune(db, name, minute):
    row = db.execute("SELECT value FROM meta WHERE key=?", ("immune:"+name,)).fetchone()
    return bool(row) and minute < int(row[0])


def infect(db, name, minute, why):
    profile, = db.execute("SELECT profile FROM characters WHERE name=?", (name,)).fetchone()
    before = json.loads(profile)
    after = before | {"illness": sickness.ONSET}
    db.execute("UPDATE characters SET profile=? WHERE name=?", (json.dumps(after), name))
    journal(db, minute, f"{name} {why}")
    reviews.changed(db, name, before, after)


def sick(db, minute):
    """Someone falls ill out of nowhere. True unless nobody can."""
    able = [name for name, (ill, _) in illness(db).items() if not ill and not immune(db, name, minute)]
    if able and not anyone_sick(db):
        infect(db, able[roll(db, "who", minute) % len(able)], minute, "fell ill.")
        return True


def spread(db, minute):
    """Each hour near someone visibly sick may pass it on."""
    now = illness(db)
    places = {place for ill, place in now.values() if ill >= sickness.VISIBLE}
    for name, (ill, place) in now.items():
        if place in places and not ill and not immune(db, name, minute) and roll(db, "catch", minute, name) % sickness.CATCHING == 0:
            infect(db, name, minute, "caught the illness.")


def recover(db, name, minute):
    db.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", ("immune:"+name, str(minute+sickness.IMMUNE_MINUTES)))
    journal(db, minute, f"{name} is well again.")


def happen(db, event):
    """Apply one world event. Return the NPCs it left with nothing to do."""
    db.execute("UPDATE events SET done=1 WHERE event_id=?", (event.event_id,))
    if event.kind == "sick":
        sick(db, event.minute)
        return ()
    return dict(clouds=clouds, storm=storm, clear=clear)[event.kind](db, event.minute) or ()
