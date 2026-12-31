"""Grief and anger let someone go on when their body asks for a rest, and the work eases the feeling a little."""
from . import food, grieving

# From this much anger on. Grief has its own threshold in grieving.py.
ANGRY = 40
# When someone usually has to stop, as (fatigue, energy), and when even these two cannot go on.
LIMITS = dict(train=(60, 30), work=(70, 20), gather=(food.MAX_FATIGUE, food.EFFORT))
LAST = (90, 10)
# How much of the feeling two hours or a shift take away.
CALMS, DISTRACTS = 20, 2
BUSY = ("train", "work", "gather", "study")


def feeling(a, kind):
    """What keeps them going, if anything does. Anger goes into training only."""
    if kind in LIMITS and a.get("grief", 0) >= grieving.HEAVY:
        return "grief"
    if kind == "train" and a.get("anger", 0) >= ANGRY:
        return "anger"


def beyond(a, kind, slack=0):
    """Whether this is more than a tired body should do."""
    fatigue, energy = LIMITS.get(kind, (101, 0))
    return a.get("fatigue", 0) >= fatigue or a.get("energy", 100) < energy-slack


def spent(a, kind):
    """Whether they are too tired for this, whatever they feel."""
    return beyond(a, kind) and (not feeling(a, kind) or a.get("fatigue", 0) >= LAST[0] or a.get("energy", 100) < LAST[1])


def eases(a, kind):
    """What it takes away from the feeling when done to the end."""
    found = {}
    if kind == "train" and a.get("anger", 0) >= 20:
        found["anger"] = -CALMS
    if kind in BUSY and a.get("grief", 0) >= grieving.VISIBLE:
        found["grief"] = -DISTRACTS
    return found


def fact(a, kind):
    found = eases(a, kind)
    text = (". Lets off some of your anger" if "anger" in found else "") + (". Keeps your mind off the bad news for a while" if "grief" in found else "")
    if beyond(a, kind) and not spent(a, kind):
        text += ". You are so tired that you would normally have to stop"
    return text
