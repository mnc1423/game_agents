"""Who was last seen where, and who has not been seen for too long. Each NPC only has their own sightings and what they were told."""
import json

from actions import lost, searching
from .events import Observation, at, called


def missing(db):
    """The one NPC who really is lost: name, since when and in which part of the forest. Nobody else knows this."""
    row = db.execute("SELECT value FROM meta WHERE key='missing'").fetchone()
    return json.loads(row[0]) if row else {}


def sightings(db, actor):
    """For each person: the minute, where, and the hours spent awake without them since."""
    row = db.execute("SELECT value FROM meta WHERE key=?", ("seen:"+actor,)).fetchone()
    return json.loads(row[0]) if row else {}


def keep(db, actor, found):
    db.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", ("seen:"+actor, json.dumps(found)))


def saw(db, observer, people, minute, place, going=None):
    words = "leaving for " + called(going) if going else at(place)
    keep(db, observer, sightings(db, observer) | {name: [minute, words, 0] for name in people})


def sighting(db, actor, person):
    """Turn someone's own last sighting into something they can tell. Return True if it is new."""
    from .perception import save
    seen = sightings(db, actor).get(person)
    if not seen:
        return False
    minute, words, _ = seen
    return bool(save(db, actor, Observation(f"absent:{actor}:{person}:{minute}", minute, "seen", "absent", actor, person, "",
                                            f"{actor} last saw {person} {words}")))


def hourly(db, minute, sleepers):
    """Count the hours apart. Return (observer, person) for everyone who has just noticed an absence."""
    where = dict(db.execute("SELECT name,json_extract(profile,'$.location') FROM characters ORDER BY rowid"))
    noticed = []
    real = missing(db)
    for name, place in where.items():
        if name in sleepers or place == lost.PLACE:
            continue
        found = sightings(db, name)
        for other in where:
            if other == name:
                continue
            if where[other] == place:
                found[other] = [minute, at(place), 0]
            elif other in found:
                found[other][2] += 1
        keep(db, name, found)
        if real:
            for other, (_, _, hours) in found.items():
                if hours >= searching.UNSEEN and sighting(db, name, other):
                    noticed.append((name, other))
    return noticed


def absent(db, actor, now, recent=False):
    """Everyone this NPC believes to be missing, with the freshest sighting they know of. Recent sightings settle the matter."""
    rows = db.execute("""SELECT other,minute,subject,source,fact FROM observations
                         WHERE observer=? AND kind='absent' ORDER BY minute,id""", (actor,)).fetchall()
    if not rows:
        return {}
    seen, found = sightings(db, actor), {}
    for person, minute, witness, source, fact in rows:
        if person == actor or seen.get(person, [-1])[0] > minute:
            continue
        # They have heard, or seen for themselves, that the person is back.
        if db.execute("""SELECT 1 FROM observations WHERE observer=? AND subject=? AND kind IN ('rescued','returned')
                         AND minute>?""", (actor, person, minute)).fetchone():
            continue
        found[person] = dict(minute=minute, witness=witness, source=source, fact=fact, hours=seen.get(person, [0, "", 0])[2])
    return {p: s for p, s in found.items() if recent or now-s["minute"] >= searching.UNSEEN*60}


def searched(db, actor, since):
    """Where this NPC knows someone has looked without finding anyone, and when."""
    return dict(db.execute("""SELECT place,max(minute) FROM observations WHERE observer=? AND kind='searched'
                              AND minute>? GROUP BY place""", (actor, since)))
