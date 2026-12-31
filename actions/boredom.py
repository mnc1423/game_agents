"""Doing the same thing for hours makes it dull. Something done for fun in between helps."""
from .leisure import KINDS

# Work and practice, but not eating or sleeping: nobody has a choice about those.
KINDS = ("study", "train", "gather", "work", *KINDS)
# Only the last day counts. This many minutes of one thing are fine, then every hour adds this much, up to 100.
SPAN, FINE, HOURLY = 1440, 180, 20
# From here on they notice it.
FROM = 20


def level(minutes):
    return max(0, min(100, round((minutes-FINE)*HOURLY/60)))


def effects(a, kind):
    """What a bored person loses by going on with it."""
    bored = a.get("bored", {}).get(kind, {}).get("level", 0)
    return {"mood": -round(bored/10), "motivation": -round(bored/20)} if bored >= FROM else {}


def fact(a, kind):
    return ". You are bored of it by now, so it costs you some good mood" if effects(a, kind) else ""
