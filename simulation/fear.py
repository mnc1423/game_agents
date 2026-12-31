"""Being hurt frightens people, and the fright outlasts the wound."""
import json

from actions import dread, exploring, food, lost, potion, questing, searching, starving, weather
from motivation.utility import regard
from .events import Event, Observation

# How cautious the four are on average.
CAUTION = 17
BADLY = 50
BEHIND = "hide behind"
# They decide again this often.
SLOT = 10
# From this much fear on, someone who was badly hurt within a day no longer trusts that they are well.
SHAKEN = 60
FEELS = ("your heart is racing", "your hands shake", "you can still feel the wound")
DOUBT = "you cannot tell if the wound has really closed"


def nerve(a):
    """How strongly danger gets to someone: more for the cautious, less for the brave."""
    return max(.5, min(1.6, 1 + (a["caution"]-CAUTION)/40 - (a["courage"]-50)/100))


def hungry(db, name, before, node, minute):
    """Count only whole hours spent very hungry, including sleep."""
    from .perception import save
    if before["hunger"] < food.DRAIN_FROM:
        node.pop("hungry_hours", None)
        return
    hours = node["hungry_hours"] = node.get("hungry_hours", 0) + 1
    if hours == starving.HOURS:
        save(db, name, Observation(f"starved:{name}:{minute}", minute, "self", "starved", name, None,
                                   node["location"], f"{name} went very hungry for {hours} hours"))


def starved(db, name, a, minute):
    row = db.execute("""
        SELECT minute FROM observations WHERE observer=? AND subject=? AND source='self' AND kind='starved'
        AND minute>? AND minute<=? ORDER BY minute DESC LIMIT 1""", (name, name, minute-starving.LASTS, minute)).fetchone()
    if row:
        age = minute-row[0]
        return dict(age=age, weight=starving.weight(nerve(a), age))


def uneasy(a):
    from .memory import ago
    return f"You have eaten since you went very hungry {ago(a['starved']['age'])}, but the thought of an empty store still makes you uneasy."


def frighten(db, name, before, minute, place, how):
    """After a wound: the deeper it is and the closer to death, the greater the fear. Return how much."""
    from .attack import change
    from .helping import profile
    from .perception import save
    a = profile(db, name)
    wound = before - a["health"]
    if wound <= 0:
        return 0
    fear = round(wound * (.6 + (100-a["health"])/100) * nerve(a))
    change(db, name, fear=fear)
    if a["health"] < BADLY:
        save(db, name, Observation(f"mauled:{name}:{minute}", minute, "self", "mauled", name, None, place, f"{name} got badly hurt {how}"))
    return fear


def shaken(db, name, a, minute):
    """Whether they are still in the grip of a bad wound, however well it has healed."""
    return a["fear"] >= SHAKEN and bool(db.execute(
        "SELECT 1 FROM observations WHERE observer=? AND subject=? AND kind='mauled' AND minute BETWEEN ? AND ?",
        (name, name, minute-1440, minute)).fetchone())


def places(db, name, a, minute):
    """Where they were badly hurt or lost in the last days, except at camp, which is home."""
    found = {}
    for place, when, kind, fact in db.execute("""
            SELECT place,minute,kind,fact FROM observations WHERE observer=? AND subject=? AND kind IN ('mauled','lost')
            AND place<>'camp' AND minute BETWEEN ? AND ? ORDER BY minute,id""", (name, name, minute-dread.LASTS, minute)):
        found[dread.area(place)] = dict(when=when, lost=kind == "lost" or place == lost.PLACE, how=fact.partition(" got badly hurt ")[2])
    for place, scare in list(found.items()):
        # Going back without being hurt again takes some of the fear away. A quest counts by where it led.
        scare["visits"] = sum(dread.area(where) == place for where, in db.execute("""
            SELECT location FROM events WHERE actor=? AND done=1 AND minute>? AND minute<=? AND kind IN ('gather','train','study','work','dine',?,?,?)""",
            (name, scare["when"], minute, exploring.KIND, searching.KIND, questing.KIND)))
        if not (heavy := dread.weight(nerve(a), minute-scare["when"], scare["visits"])):
            del found[place]
        scare["weight"] = heavy
    return found


def haunted(a, minute):
    """The same in words, for their notes."""
    from .events import at
    from .memory import ago
    found = []
    for place, scare in a.get("dread", {}).items():
        what = "you got lost there and were hurt" if scare["lost"] else f"you were badly hurt {scare['how']}"
        been = scare["visits"]
        since = "You have not been back since" if not been else f"You have been back {'once' if been == 1 else f'{been} times'} since, and nothing happened"
        found.append(f"The thought of being {at(place)} frightens you, because {what} {ago(minute-scare['when'])}. {since}.")
    return found


def scene(a, place, minute):
    """The same beside a choice that leads there."""
    from .memory import ago
    if not (scare := dread.at(a, place)):
        return ""
    return f". This is where you {'got lost and were hurt' if scare['lost'] else 'were badly hurt'} {ago(minute-scare['when'])}"


def shields(db, view):
    """Whom a frightened person could get behind, as {name: place}: those here, and those they saw elsewhere lately."""
    from .helping import occupied
    from .knowledge import can_search
    from .perception import asleep
    a = view.attributes
    if a["fear"] < potion.FEAR_FROM or a.get("raid") or lost.is_lost(view) or view.actor in occupied(db):
        return {}
    found, mine = {}, behind(db, view.actor)
    for m in view.memories:
        if m.kind != "whereabouts" or m.subject in mine or m.subject == view.actor:
            continue
        if m.place == view.location:
            if not asleep(db, m.subject):
                found[m.subject] = m.place
        elif m.place != lost.PLACE and not weather.closed(view, m.place) and can_search(db, view, m.subject):
            found[m.subject] = m.place
    return found


def behind(db, name):
    """Who is hiding behind this person now."""
    return [n for n, in db.execute("SELECT actor FROM events WHERE kind=? AND target=? AND done=0 ORDER BY seq", (BEHIND, name))]


def hide(db, view, other):
    """Get behind someone, going to them first if need be. None if they are not there after all."""
    from .clock import Clock
    from .knowledge import search
    from .perception import asleep, nearby
    place = shields(db, view)[other]
    if place != view.location:
        search(db, view, other, "hide", place)
        if other not in nearby(db, place) or asleep(db, other):
            return None
    db.execute("UPDATE events SET done=1 WHERE actor=? AND done=0 AND kind IN ('idle','react')", (view.actor,))
    event = Event(f"{BEHIND}:{view.actor}:{other}:{view.minute}", view.minute+SLOT, BEHIND, view.actor, place, other)
    Clock(db).queue.schedule(event)
    return event


def comfort(db, name, other):
    """Being close to someone eases fear as far as they are trusted. Return how much."""
    from .attack import change
    bond, = db.execute("SELECT bond FROM relations WHERE source=? AND target=?", (name, other)).fetchone()
    value = regard(json.loads(bond))
    relief = 0 if value <= -20 else round(4 + max(0, min(100, value))/16)
    change(db, name, fear=-relief)
    return relief


def hid(db, event):
    """A while behind someone. It only counts if they stayed. Everyone there remembers it, once a day."""
    from .perception import asleep, nearby, save
    if event.target not in nearby(db, event.location):
        return
    comfort(db, event.actor, event.target)
    for name in nearby(db, event.location):
        if not asleep(db, name):
            save(db, name, Observation(f"clung:{event.actor}:{event.target}:{event.minute//1440}", event.minute, "self" if name in (event.actor, event.target) else "seen", "clung",
                                       event.actor, event.target, event.location, f"{event.actor} hid behind {event.target}"))


def described(db, view):
    """Who is hiding behind whom right here."""
    from .perception import nearby
    return [f"{n} is frightened and hiding behind {'you' if name == view.actor else name}." for name in nearby(db, view.location)
            for n in behind(db, name) if n != view.actor]


def drink(db, view):
    """Use up one potion. Anyone there notices when it was not needed, and so do they."""
    from .perception import nearby, save
    actor = view.actor
    db.execute("UPDATE characters SET profile=json_set(profile,'$.potions',json_extract(profile,'$.potions')-1) WHERE name=?", (actor,))
    if view.attributes["health"] < 100:
        return
    for name in nearby(db, view.location):
        save(db, name, Observation(f"{potion.KIND}:{actor}:{view.minute}", view.minute, "self" if name == actor else "seen", "wasted", actor, None,
                                   view.location, f"{actor} drank a healing potion without being hurt"))
