"""An attack on the camp: tracks in the forest, a short fight, and what everyone remembers of it."""
import json

import world
from actions import defending, food
from . import fear
from .events import Event, Observation


def now(db):
    row = db.execute("SELECT value FROM meta WHERE key='attack'").fetchone()
    return json.loads(row[0]) if row else {}


def put(db, attack):
    db.execute("INSERT OR REPLACE INTO meta VALUES ('attack',?)", (json.dumps(attack),))


def aftermath(db):
    row = db.execute("SELECT value FROM meta WHERE key='raided'").fetchone()
    return json.loads(row[0]) if row else {}


def location(db, name):
    return db.execute("SELECT json_extract(profile,'$.location') FROM characters WHERE name=?", (name,)).fetchone()[0]


def notice(db, name, minute):
    """Tracks can be seen in the forest before an attack, and the damage at camp for a day after it."""
    from . import reviews
    from .perception import asleep, save
    attack, after = now(db), aftermath(db)
    if asleep(db, name):
        return
    if attack.get("phase") == "tracks" and location(db, name) == "forest" and save(db, name, Observation(
            f"tracks:{attack['id']}", minute, "seen", "tracks", "", "", "forest", tracks(attack["foe"]) + attack.get("cause", ""))):
        reviews.schedule(db, name, "tracks", name, f"You found fresh tracks: {attack['foe']} are heading for camp.")
    if after and minute-after["minute"] < 1440 and location(db, name) == "camp":
        save(db, name, Observation(f"attacked:{after['id']}", after["minute"], "seen", "attacked", "", "", "camp", after["fact"]))


def tracks(foe):
    return f"there were fresh tracks of {foe} in the forest, leading toward camp"


def expected(db, actor, minute):
    """The attack this NPC knows is coming, unless they also know it is over."""
    row = db.execute("""SELECT event_id,minute,fact FROM observations WHERE observer=? AND kind='tracks' AND minute>?
                        ORDER BY id DESC LIMIT 1""", (actor, minute-defending.REMEMBERED)).fetchone()
    if row and not db.execute("SELECT 1 FROM observations WHERE observer=? AND kind='attacked' AND event_id=?",
                              (actor, row[0].replace("tracks", "attacked"))).fetchone():
        return row


def senses(db, actor, place, minute, sleeping):
    """What the attack adds to this NPC's view of things."""
    attack, found = now(db), {}
    if expected(db, actor, minute):
        found["tracks"] = True
        if place == "camp" and not sleeping:
            found["defenses"] = attack.get("prepared", 0)
    if attack.get("phase") == "raid" and place == "camp" and not sleeping and minute < attack["ends"]:
        found["raid"] = dict(foe=attack["foe"], ends=attack["ends"])
    return found


def responses(db):
    """Who is doing what in the fight, as {name: (what, whom they protect)}."""
    return {name: (kind, target) for name, kind, target in db.execute(
        f"SELECT actor,kind,target FROM events WHERE done=0 AND kind IN {tuple(defending.RESPONSES)} ORDER BY seq")}


def begin(db, minute):
    """Everyone at camp drops what they are doing, asleep or not. Return them."""
    from .consequences import current, finish
    from .perception import nearby
    attack = now(db)
    put(db, attack | dict(phase="raid", ends=minute+defending.LASTS))
    present = nearby(db, "camp")
    for name in present:
        if busy := current(db, name):
            finish(db, busy, minute, f"{'woke up' if busy.kind == 'sleep' else 'stopped '+busy.kind+' early'} · {attack['foe']} attacked the camp")
        db.execute("UPDATE events SET done=1 WHERE actor=? AND done=0", (name,))
        change(db, name, fear=25)
    return present


def change(db, name, **deltas):
    for key, delta in deltas.items():
        db.execute("""UPDATE characters SET profile=json_set(profile,'$.'||?,max(0,min(100,json_extract(profile,'$.'||?)+?)))
                      WHERE name=?""", (key, key, delta, name))


def closer(db, source, target, amount):
    for key in ("trust", "friendship"):
        db.execute("""UPDATE relations SET bond=json_set(bond,'$.'||?,json_extract(bond,'$.'||?)+(100-json_extract(bond,'$.'||?))*?/100)
                      WHERE source=? AND target=?""", (key, key, key, amount, source, target))


def end(db, minute, roll):
    """Decide the fight from who stood up to it. Return what happened and everyone who is free again."""
    from .consequences import current, finish
    from .perception import nearby, save
    from .apologies import grievance
    attack, choices = now(db), responses(db)
    graph = world.load(db).nodes
    fighters = {n: target for n, (kind, target) in choices.items() if kind == defending.DEFEND}
    # Whoever got behind a fighter is protected just like someone a fighter chose to protect.
    hidden = {n: target for n, (kind, target) in choices.items() if kind == defending.HIDE and target}
    fighters |= {target: n for n, target in hidden.items() if target in fighters}
    guarded = {target: n for n, target in fighters.items() if target}
    strength = sum(defending.power(graph[n]) * (defending.GUARDING if target else 1) for n, target in fighters.items())
    strength += defending.BARRICADE * attack.get("prepared", 0) if fighters else 0
    won = strength >= attack["strength"]
    present = [n for n in nearby(db, "camp") if n in choices or not current(db, n)]
    hurt = {}
    for name in present:
        if name in fighters:
            hurt[name] = 8 + roll("wound", name) % 10 + (0 if won else 15) + (6 if fighters[name] else 0)
        elif name not in guarded and not won and roll("found", name) % 3 == 0:
            hurt[name] = 15
    for name, wound in hurt.items():
        wound = max(0, min(wound, graph[name]["health"]-defending.LOWEST))
        change(db, name, health=-wound, pain=wound)
        fear.frighten(db, name, graph[name]["health"], minute, "camp", f"when {attack['foe']} attacked the camp")
    lost = 0 if won else (food.stock(db)+1)//2
    if lost:
        food.take(db, lost)
    foe = attack["foe"]
    result = "were driven off" if won else f"took {lost} portion{'s' * (lost != 1)} of food" if lost else "left the camp in ruins"
    fact = f"{foe} attacked the camp and {result}"
    db.execute("INSERT OR REPLACE INTO meta VALUES ('raided',?)", (json.dumps(dict(id=attack["id"], minute=minute, fact=fact, won=won)),))
    db.execute("DELETE FROM meta WHERE key='attack'")
    for name in choices:
        finish(db, current(db, name), minute, dict(defend="defended the camp", hide=f"hid behind {hidden[name]} during the attack" if name in hidden else "hid during the attack", flee="fled to the inn")[choices[name][0]]
               + (f" · protected {fighters[name]}" if fighters.get(name) else ""))
    for name in present:
        save(db, name, Observation(f"attacked:{attack['id']}", minute, "self", "attacked", "", "", "camp", fact))
    for name, target in fighters.items():
        change(db, name, confidence=8 if won else 0)
        for other in fighters:
            if other != name:
                remember(db, attack["id"], minute, name, "fought", name, other)
                closer(db, name, other, 5)
        if target in present:
            for observer in (name, target):
                remember(db, attack["id"], minute, observer, "protected", target, name)
            closer(db, target, name, 15)
            change(db, target, gratitude=25)
            if target in hidden:
                fear.comfort(db, target, name)
    for coward in [n for n, (kind, _) in choices.items() if kind == defending.FLEE]:
        for other in present:
            remember(db, attack["id"], minute, coward, "deserted", coward, other)
            if remember(db, attack["id"], minute, other, "deserted", coward, other):
                grievance(db, other, coward, 20)
    return fact, hurt, [n for n in (*choices, *present) if not current(db, n)]


def remember(db, key, minute, observer, kind, subject, other):
    from .memory import KINDS
    from .perception import save
    return save(db, observer, Observation(f"raid:{key}:{subject}:{other}", minute, "self", kind, subject, other, "camp",
                                   KINDS[kind][2].format(a=subject, b=other)))


def protect(db, view, other):
    """Defend with someone behind you."""
    from .clock import Clock
    raid = view.attributes["raid"]
    db.execute("UPDATE events SET done=1 WHERE actor=? AND done=0 AND kind IN ('idle','react')", (view.actor,))
    event = Event(f"{defending.DEFEND}:{view.actor}:{other}:{view.minute}", raid["ends"], defending.DEFEND, view.actor, "camp", other)
    Clock(db).queue.schedule(event)
    return event


def hide_behind(db, view, other):
    """Hide with someone in front. It only helps if that person fights."""
    from .clock import Clock
    if other not in can_hide_behind(db, view):
        raise ValueError("Nobody to hide behind")
    db.execute("UPDATE events SET done=1 WHERE actor=? AND done=0 AND kind IN ('idle','react')", (view.actor,))
    event = Event(f"{defending.HIDE}:{view.actor}:{other}:{view.minute}", min(view.attributes["raid"]["ends"], view.minute+defending.SLOT), defending.HIDE, view.actor, "camp", other)
    Clock(db).queue.schedule(event)
    return event


def can_hide_behind(db, view):
    """Those at camp who are not hiding themselves, have nobody behind them yet and are not behind this NPC."""
    from .perception import nearby
    if not view.attributes.get("raid"):
        return []
    acting = responses(db)
    taken = {name if kind == defending.DEFEND else target for name, (kind, target) in acting.items() if target}
    hiding = {name for name, (kind, _) in acting.items() if kind == defending.HIDE}
    return [n for n in nearby(db, "camp") if n != view.actor and n not in taken | hiding]


def can_protect(db, view):
    """Those still at camp who are not already protecting this NPC."""
    from .perception import nearby
    if not view.attributes.get("raid"):
        return []
    acting = responses(db)
    if any(kind == defending.HIDE and target == view.actor for kind, target in acting.values()):
        # Someone is already behind them.
        return []
    behind = {target if kind == defending.DEFEND else name for name, (kind, target) in acting.items() if target}
    protecting_me = {name for name, (_, target) in acting.items() if target == view.actor}
    return [n for n in nearby(db, "camp") if n != view.actor and n not in behind | protecting_me]


def described(db, actor, a, minute):
    from .memory import ago
    if raid := a.get("raid"):
        doing = {defending.DEFEND: "is fighting them", defending.HIDE: "is hiding", defending.FLEE: "has run to the inn"}
        return [f"{raid['foe'].capitalize()} are attacking the camp right now! Everyone here must act at once."] + [
            f"{name} {doing[kind]}" + (f" {'behind' if kind == defending.HIDE else 'and protecting'} {'you' if target == actor else target}" if target else "") + "."
            for name, (kind, target) in responses(db).items() if name != actor]
    if known := expected(db, actor, minute):
        notes = [f"{known[2][0].upper()+known[2][1:]}, found {ago(minute-known[1])}. They have not attacked as far as you know. "
                 f"Raiders usually arrive about {defending.WARNING // 60} hours after leaving tracks like these."]
        if a.get("defenses"):
            notes.append(f"The camp's defenses are {'half ' if a['defenses'] < defending.READY else ''}ready.")
        return notes
    return []
