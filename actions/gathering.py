"""Collect food in the forest and bring it back to camp."""
from motivation.needs import Need
from . import food, sickness, weather
from .base import Action

EFFECTS = {"fatigue": food.EFFORT, "energy": -food.EFFORT}


def blocked(view):
    a = view.attributes
    if why := weather.closed(view, "forest"):
        return why
    if why := sickness.weak(view):
        return why
    if a.get("food") == food.CAPACITY:
        return "camp stores are full" if view.location == "camp" else "camp stores were full at last sight"
    if a["health"] < food.MIN_HEALTH or a["fatigue"] >= food.MAX_FATIGUE or a["energy"] < food.EFFORT:
        return "too tired or hurt to gather until you rest"


def propose(view, goal=None):
    if blocked(view):
        return ()
    return (Action("gather", view.actor, food.GATHER_MINUTES, {Need.SURVIVAL: food.HARVEST},
                   food.EFFORT, EFFECTS, "forest"),)
