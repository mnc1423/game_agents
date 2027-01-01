"""Private observations, written in the caller's transaction."""
from dataclasses import astuple, replace
import json

from actions import food, helping, market, weather
from motivation.utility import regard
from . import absence, attack, celebrations, goals, letters, noticing, reviews, shortage, theft, visitors
from .clock import Clock
from .memory import KINDS, warmth
from .events import Event, Observation, Perspective, perceive, whereabouts


def nearby(db, place):
    return [name for name, in db.execute("""
        SELECT name FROM characters WHERE json_extract(profile,'$.location')=? ORDER BY rowid
    """, (place,))]


def asleep(db, name):
    return db.execute("SELECT 1 FROM events WHERE actor=? AND kind='sleep' AND done=0", (name,)).fetchone() is not None


def save(db, name, observation):
    if observation.kind != "starved" and asleep(db, name):
        return
    if observation.kind == "whereabouts":
        db.execute("DELETE FROM observations WHERE observer=? AND subject=? AND kind='whereabouts'",
                   (name, observation.subject))
    return db.execute("""
        INSERT INTO observations(observer,event_id,minute,source,kind,subject,other,place,fact)
        VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(observer,event_id,kind) DO NOTHING
    """, (name, *astuple(observation))).rowcount


def notice(db, name):
    """Remember gathering clouds after seeing them. True the first time."""
    sky = weather.now(db)
    if sky.get("phase") != "clouds":
        return False
    place, = db.execute("SELECT json_extract(profile,'$.location') FROM characters WHERE name=?", (name,)).fetchone()
    # No people are part of it, so there is nobody to name.
    return place in weather.OUTDOORS and bool(save(db, name, Observation(
        sky["id"], Clock(db).minute, "seen", "clouds", "", "", place, "dark clouds were gathering")))


def record(db, event):
    rows = db.execute("""
        SELECT name,json_extract(profile,'$.location') AS place FROM characters
        WHERE place=? OR name=? ORDER BY rowid
    """, (event.location, event.target))
    for name, place in rows:
        view = Perspective(name, event.minute, place, {}, {})
        save(db, name, perceive(event, view))


SIGHTING_MINUTES = 4 * 60


def part(db, observer, subject, place, event, view):
    """Record only the destination and outward signs at separation."""
    minute = view.minute
    if asleep(db, observer):
        return
    key = f"{event.event_id}:{subject}"
    db.execute("DELETE FROM observations WHERE observer=? AND subject=? AND kind='signs'", (observer, subject))
    raw, = db.execute("SELECT profile FROM characters WHERE name=?", (subject,)).fetchone()
    visible = helping.signs(json.loads(raw))
    if visible or subject == event.actor:
        save(db, observer, Observation(key, minute, "seen", "whereabouts", subject, None, place,
                                       whereabouts(subject, place)))
    if visible:
        db.execute("DELETE FROM meta WHERE key=?", (f"clear:{observer}:{subject}",))
        save(db, observer, Observation(key, minute, "seen", "signs", subject, None, view.location, json.dumps(visible)))
    else:
        db.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", (f"clear:{observer}:{subject}", minute))


def move(db, view, event):
    place = event.location
    witnesses = nearby(db, view.location)
    occupants = nearby(db, place)
    if view.location != place:
        if view.location == "camp":
            db.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", ("food:"+view.actor, food.stock(db)))
        for name in witnesses:
            if name != view.actor:
                part(db, view.actor, name, view.location, event, view)
                part(db, name, view.actor, place, event, view)
                if not asleep(db, name):
                    absence.saw(db, name, [view.actor], view.minute, view.location, place)
        absence.saw(db, view.actor, [n for n in witnesses if n != view.actor], view.minute, view.location)
        absence.saw(db, view.actor, [n for n in occupants if n != view.actor], view.minute, place)
        for name in occupants:
            if name != view.actor:
                from . import recall
                recall.meet(db, name, view.actor, view.minute, place)
                recall.meet(db, view.actor, name, view.minute, place)
                noticing.meet(db, view.actor, name, view.minute)
                noticing.meet(db, name, view.actor, view.minute)
            if name != view.actor and not asleep(db, name):
                absence.saw(db, name, [view.actor], view.minute, place)
    db.execute("UPDATE characters SET profile=json_set(profile,'$.location',?) WHERE name=?",
               (place, view.actor))
    notice(db, view.actor)
    theft.notice(db, view.actor, view.minute)
    attack.notice(db, view.actor, view.minute)
    visitors.notice(db, view.actor, view.minute)
    celebrations.notice(db, view.actor, view.minute)
    if view.location != place and weather.now(db).get("phase") == "storm":
        for key, delta in weather.SOAKED.items():
            db.execute("""UPDATE characters SET profile=json_set(profile,'$.'||?,
                          max(0,min(100,json_extract(profile,'$.'||?)+?))) WHERE name=?""", (key, key, delta, view.actor))
    # Seeing who is here also corrects old beliefs about who is not.
    for subject, in db.execute("SELECT subject FROM observations WHERE observer=? AND kind='whereabouts' AND place=?",
                               (view.actor, place)).fetchall():
        if subject not in occupants:
            db.execute("DELETE FROM observations WHERE observer=? AND kind='whereabouts' AND subject=?",
                       (view.actor, subject))
    for name in occupants:
        if name != view.actor:
            if view.location != place and (name != event.target or event.kind == "look"):
                reviews.arrival(db, name, view.actor, view.attributes)
            save(db, name, Observation(event.event_id, view.minute, "seen", "whereabouts",
                                       view.actor, None, place, whereabouts(view.actor, place)))
            save(db, view.actor, Observation(f"{event.event_id}:{name}", view.minute, "seen",
                                             "whereabouts", name, None, place, whereabouts(name, place)))


def tell(db, teller, listener, observation_id, mind=None):
    row = db.execute("""
        SELECT event_id,minute,kind,subject,other,place,fact,source FROM observations
        WHERE observer=? AND id=?
    """, (teller, observation_id)).fetchone()
    if not row or row[2] == "starved" or row[2] not in KINDS or teller == listener or not db.execute("""
        SELECT 1 FROM characters a JOIN characters b
        ON json_extract(a.profile,'$.location')=json_extract(b.profile,'$.location')
        WHERE a.name=? AND b.name=?
    """, (teller, listener)).fetchone():
        raise ValueError("cannot share observation")
    observation = Observation(*row[:2], f"told:{teller}", *row[2:7])
    if observation.kind in ("returned", "rescued") and not db.execute(
            "SELECT 1 FROM observations WHERE observer=? AND event_id=? AND kind=?",
            (listener, observation.event_id, observation.kind)).fetchone():
        from . import recall
        recall.hear(db, listener, observation.subject, teller, row[7] in ("self", "seen"), observation.event_id, mind)
    if save(db, listener, observation):
        reviews.news(db, listener, teller, observation)
        if observation.kind == "attended":
            celebrations.heard(db, listener, observation)
        if observation.kind == "letter" and observation.subject == teller:
            letters.told(db, teller)


def together(db, event):
    """Remember the company. Something they agreed to do is remembered as that, once both saw it through."""
    from . import companions
    for companion in nearby(db, event.location):
        if companion == event.actor or asleep(db, companion):
            continue
        if companion == event.target:
            if db.execute("SELECT 1 FROM events WHERE actor=? AND target=? AND kind=? AND minute=? AND done=0",
                          (companion, event.actor, event.kind, event.minute)).fetchone():
                for name, other in ((event.actor, companion), (companion, event.actor)):
                    view = Perspective(name, event.minute, event.location, {}, {})
                    if save(db, name, perceive(replace(event, actor=name, target=other), view)):
                        companions.shared(db, name, other, event.kind, event.minute)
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
    sleeping_now = asleep(db, actor)
    if sleeping_now:
        attrs["food"] = None
    elif place == "camp":
        attrs["food"] = food.stock(db)
    else:
        last = db.execute("SELECT value FROM meta WHERE key=?", ("food:"+actor,)).fetchone()
        attrs["food"] = int(last[0]) if last else None
    sky = weather.now(db)
    if sky and not sleeping_now and (sky["phase"] == "storm" or db.execute(
            "SELECT 1 FROM observations WHERE observer=? AND kind='clouds' AND event_id=?", (actor, sky["id"])).fetchone()):
        attrs[sky["phase"]] = True
    attrs["sold out"] = [kind for kind in market.GOODS if db.execute(
        "SELECT 1 FROM observations WHERE observer=? AND kind='soldout' AND event_id=?",
        (actor, market.sold_out(kind, minute))).fetchone()]
    attrs.update(shortage.believes(db, actor, minute))
    if agreed := shortage.pacts(db, actor, minute):
        attrs["pacts"] = list(agreed)
    attrs.update(visitors.senses(db, actor, minute))
    if (start := celebrations.expected(db, actor, minute)) is not None:
        attrs["festival"] = start
    if mine := goals.senses(db, actor, attrs, minute):
        attrs["goal"] = mine
    from . import companions, distance, favors, fear, healing, plans, quests, routine
    if healing.treated(db, actor, minute):
        attrs["treated"] = True
    if fear.shaken(db, actor, attrs, minute):
        attrs["shaken"] = True
    if hungry := fear.starved(db, actor, attrs, minute):
        attrs["starved"] = hungry
    if scares := fear.places(db, actor, attrs, minute):
        attrs["dread"] = scares
    attrs.update(quests.senses(db, actor, minute))
    if liking := companions.opinions(db, actor, minute):
        attrs["liking"] = liking
    if dull := routine.bored(db, actor, minute):
        attrs["bored"] = dull
    if mine := plans.current(db, actor, minute):
        attrs["plan"] = mine
    if ahead := plans.believed(db, actor, minute):
        attrs["ahead"] = ahead
    if apart := distance.active(db, actor):
        attrs["distance"] = list(apart)
    if unwanted := distance.asked(db, actor, minute):
        attrs["unwanted"] = list(unwanted)
    if waiting := favors.promised(db, actor, attrs):
        attrs["errands"] = waiting
    attrs.update(attack.senses(db, actor, place, minute, sleeping_now))
    if mine := theft.known(db, actor, minute):
        attrs["stolen"], attrs["solved"] = mine[1], bool(theft.answer(db, actor, mine[0]))
    if missing := absence.absent(db, actor, minute):
        attrs["absent"] = missing
        attrs["searched"] = absence.searched(db, actor, min(m["minute"] for m in missing.values()))
    bonds = {name: json.loads(raw) for name, raw in db.execute(
        "SELECT target,bond FROM relations WHERE source=?", (actor,))}
    present = set() if sleeping_now else set(nearby(db, place)) - {actor}
    known = [Observation("", minute, "seen", "whereabouts", name, None, place, whereabouts(name, place))
             for name in sorted(present)]
    rows = db.execute("""
        SELECT event_id,minute,source,kind,subject,other,place,fact FROM observations
        WHERE observer=? AND kind='whereabouts' AND minute BETWEEN ? AND ? AND place<>?
        ORDER BY id
    """, (actor, minute-SIGHTING_MINUTES, minute, place))
    known.extend(Observation(*row) for row in rows if row[4] not in present)
    return Perspective(actor, minute, place, attrs, bonds, tuple(known), warmth(db, actor, minute))
