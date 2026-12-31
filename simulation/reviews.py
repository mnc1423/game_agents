"""Schedule a review only for a change the busy character noticed."""
import json

from actions import defending, food, helping, lost, questing, sickness, sleeping
from motivation.utility import regard
from . import distance
from .clock import Clock, PHYSICAL_INTERVAL
from .events import Event
from .memory import retold

QUIET = 60
REPEAT = 240
FINAL_MINUTES = 15
URGENT = ("resent", "badly hurt", "very sick", "ill", "storm", "tracks", "letter")


def eligible(kind, remaining):
    return kind not in ("sleep", "eat", "dine", "take medicine", "drink potion", "idle", "react", questing.KIND, *lost.KINDS, *defending.RESPONSES) and kind not in helping.EFFECTS and remaining > FINAL_MINUTES


def get(db, key):
    row = db.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
    return json.loads(row[0]) if row else {}


def put(db, key, value):
    db.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", (key, json.dumps(value)))


def allowed(history, reason, minute):
    key = reason["kind"] + ":" + reason["person"]
    return (minute-history.get(key, -REPEAT) >= REPEAT and
            (reason["kind"] in URGENT or minute-history.get("last", -QUIET) >= QUIET))


def schedule(db, actor, kind, person, fact):
    if db.execute("SELECT value FROM meta WHERE key='autonomous'").fetchone()[0] != "1":
        return
    clock = Clock(db)
    now = clock.minute
    due = now + PHYSICAL_INTERVAL
    busy = db.execute("""SELECT kind,minute,location FROM events
                         WHERE actor=? AND done=0 AND kind!='react'""", (actor,)).fetchone()
    if not busy or not eligible(busy[0], busy[1]-due):
        return
    reason = dict(kind=kind, person=person, fact=fact)
    if not allowed(get(db, "reviews:"+actor), reason, due):
        return
    pending = db.execute("SELECT event_id FROM events WHERE actor=? AND kind='react' AND done=0", (actor,)).fetchone()
    if pending:
        if kind not in URGENT or get(db, "review:"+actor).get("kind") in URGENT:
            return
        db.execute("UPDATE events SET done=1 WHERE event_id=?", pending)
    event = Event(f"react:{actor}:{now}", due, "react", actor, busy[2])
    db.execute("UPDATE events SET location=?,done=0 WHERE event_id=?", (busy[2], event.event_id))
    clock.queue.schedule(event)
    put(db, "review:"+actor, dict(reason, event_id=event.event_id))


def pending_reason(db, actor):
    reason = get(db, "review:"+actor)
    if reason and db.execute("SELECT 1 FROM events WHERE event_id=? AND done=0", (reason["event_id"],)).fetchone():
        return reason


def remember(db, actor, reason, minute):
    history = get(db, "reviews:"+actor)
    if not allowed(history, reason, minute):
        return False
    history[reason["kind"] + ":" + reason["person"]] = history["last"] = minute
    put(db, "reviews:"+actor, history)
    return True


def bond(db, actor, person):
    row = db.execute("SELECT bond FROM relations WHERE source=? AND target=?", (actor, person)).fetchone()
    return regard(json.loads(row[0])) if row else 0


def signs(a):
    visible = helping.signs(a)
    found = []
    if "tend" in visible:
        found.append("badly hurt" if visible["tend"] == "badly hurt" else "hurt")
    if "nurse" in visible:
        found.append(visible["nurse"])
    if "comfort" in visible:
        found.append(visible["comfort"])
    meal = visible.get("feed", "")
    if "hungry" in meal:
        found.append("hungry")
    if "tired" in meal or "exhausted" in meal:
        found.append("tired")
    return found


def arrival(db, actor, person, attributes):
    value = bond(db, actor, person)
    looks = signs(attributes)
    kind = "resent" if value <= -60 or person in distance.active(db, actor) else looks[0] if looks else "friend" if value >= 50 else None
    if kind:
        fact = f"{person} just arrived"
        if looks:
            fact += ", and looks " + " and ".join(helping.signs(attributes).values())
        schedule(db, actor, kind, person, fact+".")


def exhausted(a):
    return a["fatigue"] >= sleeping.EXHAUSTED or a["energy"] <= sleeping.LOW_ENERGY


def changed(db, name, before, after):
    if exhausted(after) and not exhausted(before):
        schedule(db, name, "exhausted", name, "You are exhausted.")
    if before["hunger"] < food.DRAIN_FROM <= after["hunger"]:
        schedule(db, name, "hunger", name, "You feel very hungry.")
    if before["sleepiness"] < sleeping.DRAIN_FROM <= after["sleepiness"]:
        schedule(db, name, "sleepiness", name, "You feel very sleepy.")
    if after.get("illness", 0) >= sickness.VISIBLE > before.get("illness", 0):
        schedule(db, name, "ill", name, "You have fallen ill.")
    old = signs(before)
    for sign in signs(after):
        if sign in old or (sign == "hurt" and "badly hurt" in old) or (sign == "sick" and "very sick" in old):
            continue
        for actor, in db.execute("""SELECT name FROM characters WHERE name!=?
                                    AND json_extract(profile,'$.location')=? ORDER BY rowid""", (name, after["location"])):
            schedule(db, actor, sign, name, f"{name} now looks {sign}.")


def news(db, listener, teller, observation):
    if observation.kind == "clouds":
        schedule(db, listener, "clouds", listener, f"{teller} told you dark clouds are gathering.")
    if observation.kind == "tracks":
        schedule(db, listener, "tracks", listener, f"{teller} told you that {observation.fact}.")
    if observation.kind == "absent":
        schedule(db, listener, "absent", listener, f"{teller} told you that {retold(teller, observation.fact, 'they')}.")
    if observation.kind in ("rescued", "betrayed", "struck"):
        for person in (observation.subject, observation.other):
            value = bond(db, listener, person)
            if value >= 50 or value <= -60:
                schedule(db, listener, observation.kind, person, f"{teller} told you {observation.fact.rstrip('.')}.")
                break
