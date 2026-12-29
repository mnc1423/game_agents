"""An evening festival in town, announced at least a day ahead."""
from . import food, sickness, weather
from .base import Action

KIND = "attend festival"
PLACE = "town"
OPENS = 18 * 60
LASTS = 4 * 60
AHEAD = 1440
MINUTES = 120
COST = 5
# Whoever comes here before it is over hears about it.
ANNOUNCED = ("town", "inn")
EFFECTS = {"mood": 12, "loneliness": -10, "stress": -8, "excitement": 10, "fatigue": 5, "energy": -5}
# Extra for each person they were there with, and what missing it costs someone who was never asked.
COMPANY = dict(mood=4, loneliness=-8)
CLOSER = 8
LEFT_OUT = dict(mood=-8, loneliness=15, sadness=10)

# How strongly each factor influences a choice without a model.
NOVELTY = 14
SOCIABLE_WEIGHT = .4
CURIOSITY_WEIGHT = .15
LONELY_WEIGHT = .3
CAUTION_WEIGHT = .15
GRIEF_WEIGHT = .3


def first_evening(minute):
    """When a festival announced now opens."""
    return (minute + AHEAD - OPENS + 1439) // 1440 * 1440 + OPENS


def ahead(view):
    """They know of a festival that has not opened yet, so they can only make plans for it."""
    start = view.attributes.get("festival")
    return start is not None and view.minute < start


def blocked(view):
    start = view.attributes.get("festival")
    if start is None:
        return
    if why := weather.closed(view, PLACE) or sickness.weak(view):
        return why
    if view.attributes["health"] < food.MIN_HEALTH:
        return "you are too badly hurt to walk to town until you rest"
    if view.minute < start:
        return "the festival has not opened yet"
    if view.minute > start + LASTS - MINUTES:
        return "the festival is almost over"


def propose(view, goal=None):
    if view.attributes.get("festival") is None or blocked(view):
        return ()
    return (Action(KIND, view.actor, MINUTES, {}, COST, EFFECTS, PLACE),)
