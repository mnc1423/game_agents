"""Work a shift at the inn for coins."""
from motivation.needs import Need
from . import driven, money, sickness
from .base import Action

EFFECTS = {"fatigue": money.EFFORT, "energy": -money.EFFORT}


def blocked(view):
    a = view.attributes
    if why := sickness.weak(view):
        return why
    if a["health"] < 30 or driven.spent(a, "work"):
        return "too tired or hurt to work until you rest"


def propose(view, goal=None):
    if blocked(view):
        return ()
    return (Action("work", view.actor, money.WORK_MINUTES, {Need.WEALTH: money.WAGE}, money.EFFORT, EFFECTS, money.PLACE),)
