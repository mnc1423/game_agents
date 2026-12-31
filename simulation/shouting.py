"""Someone angry can shout at whoever is there, whether or not that person has done anything."""
from .events import Observation

VERB = "shout"
# From this much anger on, so that someone just slapped or shouted at can shout back, and how long before the same person can be shouted at again.
ANGRY = 20
AGAIN = 4 * 60
RELIEF = dict(anger=-15, stress=-5)
HURT = dict(anger=25, mood=-10, sadness=5)
BOND = dict(trust=-6, friendship=-4)
RESENT = 12


def around(db, view):
    """Who is there to be shouted at. Someone asleep or busy with help is left alone."""
    from actions import lost
    from .helping import occupied
    from .perception import nearby
    if view.attributes.get("anger", 0) < ANGRY or view.attributes.get("raid") or lost.is_lost(view):
        return []
    busy = occupied(db)
    if view.actor in busy:
        return []
    lately = {n for n, in db.execute("SELECT subject FROM observations WHERE observer=? AND other=? AND kind='shouted' AND source='self' AND minute>?",
                                     (view.actor, view.actor, view.minute-AGAIN))}
    return [n for n in nearby(db, view.location) if n != view.actor and n not in busy | lately]


def words(name):
    return f"shout at {name}. It lets off some of your anger. That hurts {name}, who will remember it. Anyone else awake here will remember it too"


def shout(db, view, other):
    """The one shouted at gets angry too, and may shout back."""
    from . import reviews
    from .apologies import grievance
    from .attack import change
    from .perception import asleep, nearby, save
    actor, minute = view.actor, view.minute
    if other not in around(db, view):
        raise ValueError("Nobody to shout at")
    change(db, actor, **RELIEF)
    change(db, other, **HURT)
    for key, delta in BOND.items():
        db.execute(f"UPDATE relations SET bond=json_set(bond,'$.{key}',max(0,json_extract(bond,'$.{key}')+?)) WHERE source=? AND target=?", (delta, other, actor))
    grievance(db, other, actor, RESENT)
    for name in nearby(db, view.location):
        if not asleep(db, name):
            save(db, name, Observation(f"shouted:{actor}:{other}:{minute}", minute, "self" if name in (actor, other) else "seen", "shouted",
                                       other, actor, view.location, f"{actor} shouted at {other}"))
    reviews.schedule(db, other, "resent", actor, f"{actor} just shouted at you.")


def motive(view, other, regard):
    """Without a model: anger and dislike against patience and care."""
    a = view.attributes
    return dict(anger=round(.9*a["anger"]), company=-round(.4*regard), care=-round(.5*a["compassion"]), patience=-round(.4*a["patience"]))
