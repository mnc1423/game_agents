"""Get to know one part of the deep forest, for someone whose goal it is."""
from . import food, sickness, weather
from .base import Action

KIND = "explore"
MINUTES = 120
EFFORT = 12
EFFECTS = {"fatigue": EFFORT, "energy": -EFFORT, "mood": 4, "stress": -4}


def left(view):
    goal = view.attributes.get("goal") or {}
    return [part for part in weather.PARTS if part not in goal["seen"]] if goal.get("key") == "trails" else []


def blocked(view):
    a = view.attributes
    if not left(view):
        return
    if a["goal"]["full"]:
        return "you have already explored a new part today"
    if why := weather.closed(view, "forest"):
        return why
    if why := sickness.weak(view):
        return why
    if a["health"] < food.MIN_HEALTH or a["fatigue"] >= food.MAX_FATIGUE or a["energy"] < EFFORT:
        return "too tired or hurt to explore until you rest"


def propose(view, goal=None):
    if blocked(view):
        return ()
    return tuple(Action(KIND, view.actor, MINUTES, {}, EFFORT, EFFECTS, part) for part in left(view))
