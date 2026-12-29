"""Private observations, written in the caller's transaction."""
from dataclasses import astuple, replace
import json

from motivation.utility import regard
from .clock import Clock
from .memory import KINDS, warmth
from .events import Event, Observation, Perspective, perceive, whereabouts


def nearby(db, place):
    return [name for name, in db.execute("""
        SELECT name FROM characters WHERE json_extract(profile,'$.location')=? ORDER BY rowid
    """, (place,))]


def save(db, name, observation):
    if observation.kind == "whereabouts":
        db.execute("DELETE FROM observations WHERE observer=? AND subject=? AND kind='whereabouts'",
                   (name, observation.subject))
    db.execute("""
        INSERT INTO observations(observer,event_id,minute,source,kind,subject,other,place,fact)
        VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(observer,event_id,kind) DO NOTHING
    """, (name, *astuple(observation)))


def record(db, event):
    rows = db.execute("""
        SELECT name,json_extract(profile,'$.location') AS place FROM characters
        WHERE place=? OR name=? ORDER BY rowid
    """, (event.location, event.target))
    for name, place in rows:
        view = Perspective(name, event.minute, place, {}, {})
        save(db, name, perceive(event, view))


def move(db, view, event):
    place = event.location
    witnesses = nearby(db, view.location)
    occupants = nearby(db, place)
    db.execute("UPDATE characters SET profile=json_set(profile,'$.location',?) WHERE name=?",
               (place, view.actor))
    # Seeing who is here also corrects old beliefs about who is not.
    for subject, in db.execute("SELECT subject FROM observations WHERE observer=? AND kind='whereabouts' AND place=?",
                               (view.actor, place)).fetchall():
        if subject not in occupants:
            db.execute("DELETE FROM observations WHERE observer=? AND kind='whereabouts' AND subject=?",
                       (view.actor, subject))
    for name in dict.fromkeys(witnesses + occupants):
        if name != view.actor:
            save(db, name, Observation(event.event_id, view.minute, "seen", "whereabouts",
                                       view.actor, None, place, whereabouts(view.actor, place)))
    for name in occupants:
        if name != view.actor:
            save(db, view.actor, Observation(f"{event.event_id}:{name}", view.minute, "seen",
                                             "whereabouts", name, None, place, whereabouts(name, place)))


def tell(db, teller, listener, observation_id):
    row = db.execute("""
        SELECT event_id,minute,kind,subject,other,place,fact FROM observations
        WHERE observer=? AND id=?
    """, (teller, observation_id)).fetchone()
    if not row or row[2] not in KINDS or teller == listener or not db.execute("""
        SELECT 1 FROM characters a JOIN characters b
        ON json_extract(a.profile,'$.location')=json_extract(b.profile,'$.location')
        WHERE a.name=? AND b.name=?
    """, (teller, listener)).fetchone():
        raise ValueError("cannot share observation")
    save(db, listener, Observation(*row[:2], f"told:{teller}", *row[2:]))


def together(db, event):
    """Remember the company. Something they agreed to do is remembered as that, once both saw it through."""
    for companion in nearby(db, event.location):
        if companion == event.actor:
            continue
        if companion == event.target:
            if db.execute("SELECT 1 FROM events WHERE actor=? AND target=? AND kind=? AND minute=? AND done=0",
                          (companion, event.actor, event.kind, event.minute)).fetchone():
                for name, other in ((event.actor, companion), (companion, event.actor)):
                    view = Perspective(name, event.minute, event.location, {}, {})
                    save(db, name, perceive(replace(event, actor=name, target=other), view))
            continue
        shared = Event(f"{event.event_id}:{companion}", event.minute, "together",
                       event.actor, event.location, companion)
        for name, other in ((event.actor, companion), (companion, event.actor)):
            bond, = db.execute("SELECT bond FROM relations WHERE source=? AND target=?",
                               (name, other)).fetchone()
            if regard(json.loads(bond)) > -20:
                view = Perspective(name, event.minute, event.location, {}, {})
                save(db, name, perceive(replace(shared, actor=name, target=other), view))


def perspective(db, actor):
    row = db.execute("SELECT profile FROM characters WHERE name=?", (actor,)).fetchone()
    if not row:
        raise ValueError("unknown actor")
    attrs = json.loads(row[0])
    minute = Clock(db).minute
    place = attrs["location"]
    bonds = {name: json.loads(raw) for name, raw in db.execute(
        "SELECT target,bond FROM relations WHERE source=?", (actor,))}
    present = set(nearby(db, place)) - {actor}
    known = [Observation("", minute, "seen", "whereabouts", name, None, place, whereabouts(name, place))
             for name in sorted(present)]
    rows = db.execute("""
        SELECT event_id,minute,source,kind,subject,other,place,fact FROM observations
        WHERE observer=? AND kind='whereabouts' AND minute BETWEEN ? AND ? AND place<>?
        ORDER BY id
    """, (actor, minute-240, minute, place))
    known.extend(Observation(*row) for row in rows if row[4] not in present)
    return Perspective(actor, minute, place, attrs, bonds, tuple(known), warmth(db, actor, minute))
