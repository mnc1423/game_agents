"""Search one part of the deep forest for someone who has not been seen for too long."""
from motivation.needs import Need
from . import food, sickness, weather
from .base import Action

KIND = "search"
PARTS = weather.PARTS
MINUTES = 90
EFFORT = 10
EFFECTS = {"fatigue": EFFORT, "energy": -EFFORT}
# Awake hours without a sighting before someone counts as missing.
UNSEEN = 8

# How strongly each factor influences a choice without a model.
WORRY = 35
COMPASSION_WEIGHT = .45
BOND_WEIGHT = .35
HOURS_WEIGHT = 1.5
MOST_HOURS = 16
TIRED_WEIGHT = .25
SEARCHED = 30


def blocked(view):
    a = view.attributes
    if not a.get("absent"):
        return
    if why := weather.closed(view, "forest"):
        return why
    if why := sickness.weak(view):
        return why
    if a["health"] < food.MIN_HEALTH or a["fatigue"] >= food.MAX_FATIGUE or a["energy"] < EFFORT:
        return "too tired or hurt to search until you rest"


def propose(view, goal=None):
    if not view.attributes.get("absent") or blocked(view):
        return ()
    return tuple(Action(KIND, view.actor, MINUTES, {Need.SAFETY: EFFORT}, EFFORT, EFFECTS, part) for part in PARTS)
