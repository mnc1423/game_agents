"""Eat a meal from the shared camp stores."""
from motivation.needs import Need
from . import food
from .base import Action

EFFECTS = {"hunger": -food.EAT_RELIEF}


def blocked(view):
    if view.attributes["hunger"] < food.EAT_FROM and not view.attributes.get("starved"):
        return "not hungry enough to eat"
    if view.attributes.get("food") == 0:
        return "no food at camp" if view.location == "camp" else "no food when you last saw camp"


def propose(view, goal=None):
    if blocked(view):
        return ()
    return (Action("eat", view.actor, food.EAT_MINUTES, {Need.SURVIVAL: food.EAT_RELIEF}, 0, EFFECTS, "camp"),)
