"""Run the real decision code in a throwaway save, with and without one change."""
from functools import lru_cache
import json
from pathlib import Path
import sqlite3
import tempfile

import world
from simulation import activities as sim
from simulation.events import Event
from simulation.perception import perspective, record

NAMES = list(world.PROFILES)
PLACES = {"library": "study", "training ground": "train", "camp": "rest", "inn": "rest"}
BONDS = {"Friend": dict(trust=95, friendship=95), "Neutral": {},
         "Betrayer": dict(trust=20, friendship=35, resentment=60)}
# What the other person did two days before the case starts.
PAST = {"Friend": "rescued", "Betrayer": "betrayed"}
START = 3*1440 + 9*60
ARRIVALS = ["Already there", "Walks in later"]
WHY = dict(avoid="avoiding them", join="joining them")


@lru_cache(1)
def blank():
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "lab.db"
        world.init(path)
        db = sqlite3.connect(path)
        # Everyone starts out of sight, so only the people in a case can matter.
        db.execute("UPDATE characters SET profile=json_set(profile,'$.location','road')")
        db.execute("UPDATE meta SET value='lab' WHERE key='seed'")
        db.execute("UPDATE meta SET value=? WHERE key='minute'", (str(START),))
        db.commit()
        data = db.serialize()
        db.close()
        return data


def stage(actor, **attrs):
    db = sqlite3.connect(":memory:")
    db.deserialize(blank())
    with db:
        change(db, actor, location="camp", **attrs)
    return db


def change(db, actor, **attrs):
    db.execute("UPDATE characters SET profile=json_patch(profile,?) WHERE name=?", (json.dumps(attrs), actor))


def outcome(db, actor):
    """What the NPC is doing now, and the cause saved with that choice."""
    row = db.execute("SELECT event_id,kind,location FROM events WHERE actor=? AND done=0 AND kind NOT IN ('idle','react')",
                     (actor,)).fetchone()
    if not row:
        return "idle", "nothing appeals"
    cause = json.loads(db.execute("SELECT value FROM meta WHERE key=?", ("choice:"+actor,)).fetchone()[0])["cause"]
    return f"{row[1]} · {row[2]}", WHY.get(cause, cause)


def decide(db, actor):
    with db:
        sim.choose_next(db, actor)
    return outcome(db, actor)


def state_saves(character, **attrs):
    """The same moment, first rested and calm, then in the given state."""
    saves = stage(character), stage(character, **attrs)
    for db in saves:
        decide(db, character)
    return saves


def situation_saves(character, fatigue, other, bond, place, timing, noticed, hours):
    """The same moment, first alone, then with someone at a place the NPC may know about."""
    if character == other:
        raise ValueError
    mood = dict(fatigue=fatigue, energy=100-fatigue)
    alone = stage(character, **mood)
    decide(alone, character)
    db = stage(character, **mood)
    later = timing == "Walks in later"
    with db:
        db.execute("UPDATE relations SET bond=json_patch(bond,?) WHERE source=? AND target=?",
                   (json.dumps(BONDS[bond]), character, other))
        if bond in PAST:
            record(db, Event("lab:past", START-2880, PAST[bond], character, "camp", other))
        # Setting off from camp is noticed there. Coming in from the road is not.
        change(db, other, fatigue=20, location="camp" if noticed and not later else "road")
        if later:
            sim.choose_next(db, character)
            db.execute("UPDATE meta SET value='1' WHERE key='autonomous'")
    if later:
        sim.advance(db, START+30)
    with db:
        sim.start(db, PLACES[place], other, place)
    if later:
        sim.advance(db, START+45)
    else:
        sim.advance(db, START+60*hours)
    # What they knew when deciding, before walking in on anyone.
    facts = [m.fact for m in perspective(db, character).memories if m.subject == other and m.kind == "whereabouts"]
    if not later:
        decide(db, character)
    return alone, db, facts[0] if facts else "nothing"


def state(character, **attrs):
    before, after = state_saves(character, **attrs)
    now, why = outcome(after, character)
    return {"Rested and calm": outcome(before, character)[0], "In this state": now, "Why": why}


def situation(character, fatigue, other, *rest, **named):
    alone, db, knows = situation_saves(character, fatigue, other, *rest, **named)
    decision, why = outcome(db, character)
    return {"Alone": outcome(alone, character)[0], "With them": decision,
            "Knows": knows, "Why": why}
