"""Work a shift at the inn for coins."""
from motivation.needs import Need
from . import driven, money, sickness
from .base import Action

SHIFT = 12
EFFORT = 20
EFFECTS = {"fatigue": money.EFFORT, "energy": -money.EFFORT}


def blocked(view):
    a = view.attributes
    if why := sickness.weak(view):
        return why
    if a["health"] < 30 or driven.spent(a, "work"):
        return "too tired or hurt to work"


def propose(view, goal=None):
    if blocked(view):
        return ()
    return (Action("work", view.actor, money.WORK_MINUTES, {Need.WEALTH: money.WAGE}, money.EFFORT, EFFECTS, money.PLACE),)


class Mine:
    EFFECTS = {"fatigue": EFFORT, "energy": -EFFORT}

    def blocked(self, view):
        if view.attributes.get("mine", 0) <= view.minute:
            return "there is no known shift at the mine"
        return blocked(view)

    def propose(self, view, goal=None):
        if self.blocked(view):
            return ()
        return (Action("mine", view.actor, money.WORK_MINUTES, {Need.WEALTH: SHIFT}, EFFORT, self.EFFECTS, "old mine"),)
