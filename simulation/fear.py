"""Being hurt frightens people, and the fright outlasts the wound."""
from actions import potion
from .events import Observation

# How cautious the four are on average.
CAUTION = 17
BADLY = 50
# From this much fear on, someone who was badly hurt within a day no longer trusts that they are well.
SHAKEN = 60
FEELS = ("your heart is racing", "your hands shake", "you can still feel the wound")
DOUBT = "you cannot tell if the wound has really closed"


def nerve(a):
    """How strongly danger gets to someone: more for the cautious, less for the brave."""
    return max(.5, min(1.6, 1 + (a["caution"]-CAUTION)/40 - (a["courage"]-50)/100))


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
