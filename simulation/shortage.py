"""A food shortage, and what each NPC knows of it. They learn of poor harvests by gathering and of prices by visiting town."""
import json

from actions import food, market, scarcity
from .events import Observation

# Each belief lasts until the opposite is seen or heard.
OPPOSITES = {"scarce": "plenty", "dear": "cheap"}


def now(db):
    row = db.execute("SELECT value FROM meta WHERE key='shortage'").fetchone()
    return json.loads(row[0]) if row else {}


def believes(db, actor, minute):
    """What this NPC takes to be true, whether or not it still is."""
    found = {}
    for bad, good in OPPOSITES.items():
        row = db.execute("""SELECT kind FROM observations WHERE observer=? AND kind IN (?,?) AND minute BETWEEN ? AND ?
                            ORDER BY minute DESC,id DESC LIMIT 1""", (actor, bad, good, minute-scarcity.BELIEVED, minute)).fetchone()
        if row and row[0] == bad:
            found[bad] = True
    return found


def learn(db, actor, minute, kind, place):
    """Compare what they just found with what they expected."""
    from .perception import save
    short, believed = now(db), believes(db, actor, minute)
    if short and kind not in believed:
        fact = ("there was very little left to gather in the forest" if kind == "scarce" else
                f"food at the market cost {scarcity.PRICE} coins a portion, twice the usual price")
        save(db, actor, Observation(f"{kind}:{minute}", minute, "seen", kind, "", "", place, fact))
    elif not short and kind in believed:
        fact = "the forest was full of food again" if kind == "scarce" else "food at the market was back to its usual price"
        save(db, actor, Observation(f"{OPPOSITES[kind]}:{minute}", minute, "seen", OPPOSITES[kind], "", "", place, fact))


def pacts(db, actor, minute):
    """Whom they have agreed with to eat less, and when."""
    if "plenty" in {k for k, in db.execute("SELECT kind FROM observations WHERE observer=? AND kind='plenty' AND minute>?",
                                            (actor, minute-scarcity.PACT_LASTS))} and "scarce" not in believes(db, actor, minute):
        return {}
    return dict(db.execute("""SELECT other,max(minute) FROM observations WHERE observer=? AND kind='pact' AND minute>? AND minute<=?
                              GROUP BY other ORDER BY other""", (actor, minute-scarcity.PACT_LASTS, minute)))


def agree(db, actor, other, minute, place, key):
    from .perception import save
    for name, partner in ((actor, other), (other, actor)):
        save(db, name, Observation(key, minute, "self", "pact", name, partner, place,
                                   f"{name} and {partner} agreed to eat camp food only when very hungry"))
    db.execute("INSERT INTO journal(actor,target,note) VALUES (?,?,?)", (actor, other,
               f"Day {minute//1440+1} {minute//60%24:02d}:{minute%60:02d} · {actor} and {other} agreed to eat camp food only when very hungry"))


def can_suggest(db, actor, other, minute):
    from .perception import perspective
    a = perspective(db, actor).attributes
    return bool((a.get("scarce") or a.get("dear")) and other not in pacts(db, actor, minute))


def witnesses(db, actor):
    from .perception import asleep, nearby
    return [n for n in nearby(db, "camp") if n != actor and not asleep(db, n)]


def eaten(db, actor, minute, hunger, before):
    """Someone has just taken food from the stores. Whoever is there sees it."""
    from .perception import save
    if not now(db):
        return
    agreed = pacts(db, actor, minute)
    for name in witnesses(db, actor):
        theirs, = db.execute("SELECT json_extract(profile,'$.hunger') FROM characters WHERE name=?", (name,)).fetchone()
        if hunger < scarcity.PACT_HUNGER and name in agreed:
            kind, fact = "broke", f"{actor} ate before being very hungry, against the agreement with {name}"
        elif before <= food.SHORT and theirs >= scarcity.ENVY:
            kind, fact = "took", f"{actor} ate one of the last portions while {name} was hungry"
        else:
            continue
        key = f"{kind}:{actor}:{minute}:{name}" if kind == "broke" else f"{kind}:{actor}:{minute}"
        incident = Observation(key, minute, "self", kind, actor, name, "camp", fact)
        if save(db, name, incident) and kind == "broke":
            from .apologies import grievance
            save(db, actor, incident)
            grievance(db, name, actor, 10)


def brought(db, actor, minute, before, after):
    from .perception import save
    if not now(db) or after <= before or before > food.SHORT:
        return
    count = after-before
    for name in witnesses(db, actor):
        save(db, name, Observation(f"brought:{actor}:{minute}", minute, "self", "brought", actor, name, "camp",
                                   f"{actor} brought {count} portion{'s' * (count > 1)} of food when camp was short"))


def described(actor, a, agreed):
    """What they know, in plain words."""
    notes = []
    if a.get("scarce"):
        notes.append(f"The forest has very little food left. Two hours of gathering brings back only {scarcity.HARVEST} portion.")
    if a.get("dear"):
        notes.append(f"Food at the market now costs {scarcity.PRICE} coins a portion, twice the usual price.")
    if agreed:
        notes.append(f"You and {' and '.join(agreed)} agreed to eat camp food only when very hungry. "
                     + ("You are very hungry now." if a["hunger"] >= scarcity.PACT_HUNGER else "You are not very hungry yet."))
    return notes
