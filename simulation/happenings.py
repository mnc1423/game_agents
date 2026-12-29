"""Things that happen to the whole camp. They wait in the event queue like activities do, under the name "world"."""
import hashlib
import json

import world
from actions import food, lost, market, scarcity, searching, sickness, weather
from . import absence, reviews, shortage
from .clock import Clock, PHYSICAL_INTERVAL
from .consequences import current, finish, wait
from .events import Event, Observation
from .helping import occupied, profile
from .perception import asleep, move, notice, perspective, record, save

WORLD = "world"
DAWN = 6 * 60
# With random events on, one day in this many brings each of these.
STORMS = 7
ILLNESSES = 10
LOST = 12
SHORTAGES = 12


def roll(db, *key):
    """The same save always gets the same luck."""
    seed, = db.execute("SELECT value FROM meta WHERE key='seed'").fetchone()
    return int(hashlib.sha256(json.dumps([seed, WORLD, *key]).encode()).hexdigest(), 16)


def random_events(db):
    return db.execute("SELECT 1 FROM meta WHERE key='events' AND value='1'").fetchone() is not None


def set_random(db, on):
    db.execute("INSERT OR REPLACE INTO meta VALUES ('events',?)", (str(int(on)),))
    if not on:
        db.execute("UPDATE events SET done=1 WHERE actor=? AND kind IN ('clouds','sick','lost','spoil') AND done=0", (WORLD,))


def queue(db, kind, minute):
    Clock(db).queue.schedule(Event(f"{kind}:{minute}", minute, kind, WORLD, "camp"))


def daily(db, minute):
    """At dawn, decide whether something will happen at some point that day."""
    if minute % 1440 != DAWN or not random_events(db) or absence.missing(db):
        return
    if not weather.now(db) and roll(db, "storm", minute) % STORMS == 0:
        queue(db, "clouds", minute + 1 + roll(db, "hour", minute) % (12*60))
    if not anyone_sick(db) and roll(db, "illness", minute) % ILLNESSES == 0:
        queue(db, "sick", minute + 1 + roll(db, "onset", minute) % (12*60))
    if roll(db, "lost", minute) % LOST == 0:
        queue(db, "lost", minute + 1 + roll(db, "walk", minute) % (10*60))
    if not shortage.now(db) and roll(db, "shortage", minute) % SHORTAGES == 0:
        queue(db, "spoil", minute + 1 + roll(db, "spoiling", minute) % (12*60))


def trigger(db, kind):
    """Start something now, at the player's request."""
    if kind == "sickness":
        if anyone_sick(db):
            raise ValueError("Someone is already sick.")
        if not sick(db, Clock(db).minute):
            raise ValueError("Everyone has just recovered and cannot fall ill again yet.")
        return
    if kind == "missing":
        if absence.missing(db):
            raise ValueError("Someone is already missing.")
        if weather.now(db).get("phase") == "storm":
            raise ValueError("The forest is closed until the storm passes.")
        if not lose(db, Clock(db).minute):
            raise ValueError("Everyone is asleep, busy helping someone, sick or badly hurt.")
        return
    if kind == "shortage":
        if shortage.now(db):
            raise ValueError("Food is already short.")
        spoil(db, Clock(db).minute)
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


def spoil(db, minute):
    """Half the stores rot at once. Poor harvests and high prices are left for the NPCs to discover."""
    lost_food = (food.stock(db)+1)//2
    food.take(db, lost_food)
    left = market.stock(db, minute)
    db.execute("INSERT OR REPLACE INTO meta VALUES ('shortage',?)", (json.dumps(dict(since=minute)),))
    db.execute("INSERT OR REPLACE INTO meta VALUES ('market',?)", (json.dumps(dict(
        day=market.day(minute), left=left | {market.FOOD: min(left[market.FOOD], scarcity.STOCK)})),))
    queue(db, "harvest", minute + scarcity.DAYS*1440)
    journal(db, minute, f"A food shortage began. {lost_food} portion{'s' * (lost_food != 1)} of camp food spoiled.")
    for name in people(db) if lost_food else ():
        if profile(db, name)["location"] == "camp" and save(db, name, Observation(
                f"spoiled:{minute}", minute, "seen", "spoiled", "", "", "camp", "half of the food at camp had spoiled")):
            reviews.schedule(db, name, "spoiled", name, "Half of the food at camp has just spoiled.")


def put(db, name, **values):
    db.execute("UPDATE characters SET profile=json_patch(profile,?) WHERE name=?", (json.dumps(values), name))


def lose(db, minute):
    """Someone goes for a walk and loses their way. Those they leave behind only see them set out."""
    able = [n for n in people(db) if not asleep(db, n) and n not in occupied(db)
            for a in [profile(db, n)] if a["health"] >= 40 and a["illness"] < sickness.VISIBLE]
    if not able:
        return False
    name = able[roll(db, "stray", minute) % len(able)]
    if busy := current(db, name):
        finish(db, busy, minute, f"stopped {busy.kind} early and went for a walk")
    db.execute("UPDATE events SET done=1 WHERE actor=? AND done=0", (name,))
    move(db, perspective(db, name), Event(f"walk:{name}:{minute}", minute, "walk", name, "forest"))
    a = profile(db, name)
    put(db, name, location=lost.PLACE, health=min(a["health"], lost.HEALTH),
        **{key: min(100, a[key]+delta) for key, delta in lost.HURT.items()})
    part = searching.PARTS[roll(db, "part", minute) % len(searching.PARTS)]
    db.execute("INSERT OR REPLACE INTO meta VALUES ('missing',?)", (json.dumps(dict(name=name, since=minute, part=part)),))
    save(db, name, Observation(f"lost:{minute}", minute, "self", "lost", name, None, lost.PLACE, f"{name} got lost in the forest"))
    queue(db, "home", minute+lost.LONGEST)
    journal(db, minute, f"{name} went for a walk, fell and got lost deep in the forest.")
    if db.execute("SELECT 1 FROM meta WHERE key='autonomous' AND value='1'").fetchone():
        wait(db, perspective(db, name), PHYSICAL_INTERVAL)
    return True


def ended(db, name, minute, why):
    """Whatever they were doing out there stops, and nobody is missing any more."""
    if busy := current(db, name):
        finish(db, busy, minute, why)
    db.execute("UPDATE events SET done=1 WHERE done=0 AND (actor=? OR (actor=? AND kind='home'))", (name, WORLD))
    db.execute("DELETE FROM meta WHERE key='missing'")


def come_home(db, name, minute):
    since = absence.missing(db)["since"]
    ended(db, name, minute, "stumbled out of the forest")
    put(db, name, location="forest")
    move(db, perspective(db, name), Event(f"home:{name}:{minute}", minute, "walk", name, "camp"))
    record(db, Event(f"returned:{name}:{minute}", minute, "returned", name, "camp"))
    journal(db, minute, f"{name} got back to camp alone after {(minute-since+30)//60} hours lost.")
    return True


def try_home(db, event):
    """One attempt in a few works out. The others lead to another part of the forest."""
    gone, minute = absence.missing(db), event.minute
    if not gone:
        return
    if roll(db, "way", minute) % lost.LUCK == 0:
        come_home(db, event.actor, minute)
        return
    gone["part"] = searching.PARTS[roll(db, "wander", minute) % len(searching.PARTS)]
    db.execute("UPDATE meta SET value=? WHERE key='missing'", (json.dumps(gone),))


def heard(db, name, begun, end):
    """Whether they called out at any point during a search."""
    return any(int(key.rsplit(":", 1)[1]) < end for key, in db.execute(
        "SELECT event_id FROM events WHERE actor=? AND kind=? AND minute>?", (name, lost.CALL, begun)))


def look_around(db, event):
    """End a search. Return whoever else is free to choose again because the search is over."""
    minute, place, gone = event.minute, event.location, absence.missing(db)
    begun = int(event.event_id.rsplit(":", 1)[1])
    if not gone or not (gone["part"] == place or heard(db, gone["name"], begun, minute)):
        for person in absence.absent(db, event.actor, minute):
            save(db, event.actor, Observation(f"{event.event_id}:{person}", minute, "self", "searched", event.actor, person, place,
                                              f"{event.actor} searched the {place} for {person} and found nobody"))
        return ()
    name = gone["name"]
    ended(db, name, minute, f"was found by {event.actor}")
    put(db, name, location=place)
    others = [n for n, in db.execute("SELECT actor FROM events WHERE kind=? AND location=? AND done=0 ORDER BY seq", (searching.KIND, place))]
    for other in others:
        finish(db, current(db, other), minute, f"stopped searching · {name} was found")
    for finder in (event.actor, *others):
        graph = world.load(db)
        note = world.apply(graph, dict(actor=name, target=finder, kind="rescued"))
        db.execute("UPDATE characters SET profile=? WHERE name=?", (json.dumps(graph.nodes[name]), name))
        db.execute("UPDATE relations SET bond=? WHERE source=? AND target=?", (json.dumps(graph[name][finder]), name, finder))
        db.execute("INSERT INTO journal(actor,target,note) VALUES (?,?,?)", (name, finder, note))
        record(db, Event(f"found:{finder}:{minute}", minute, "rescued", name, place, finder))
    for person in (name, *others):
        move(db, perspective(db, person), Event(f"back:{person}:{minute}", minute, "walk", person, "camp"))
    return [name, *others]


def happen(db, event):
    """Apply one world event. Return the NPCs it left with nothing to do."""
    db.execute("UPDATE events SET done=1 WHERE event_id=?", (event.event_id,))
    if event.kind == "spoil":
        if not (absence.missing(db) or shortage.now(db)):
            spoil(db, event.minute)
        return ()
    if event.kind == "harvest":
        db.execute("DELETE FROM meta WHERE key='shortage'")
        journal(db, event.minute, "The forest and the market have plenty of food again.")
        return ()
    if event.kind == "home":
        name = absence.missing(db).get("name")
        return [name] if name and come_home(db, name, event.minute) else ()
    if event.kind == "lost":
        if not (absence.missing(db) or weather.now(db) or anyone_sick(db)):
            lose(db, event.minute)
        return ()
    if absence.missing(db) and event.kind in ("sick", "clouds"):
        return ()
    if event.kind == "sick":
        sick(db, event.minute)
        return ()
    return dict(clouds=clouds, storm=storm, clear=clear)[event.kind](db, event.minute) or ()
