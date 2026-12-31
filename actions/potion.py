"""Drink one of your own healing potions, wherever you are. Nobody needs a reason to."""
from motivation.needs import Need
from .base import Action

KIND = "drink potion"
MINUTES = 10
HEALS = 30
EFFECTS = {"health": HEALS}
# What everyone carries when a new game begins.
START = 2

# How strongly each factor influences a choice without a model.
WOUND_WEIGHT, WOUND_FROM = 2, 30
FEAR_WEIGHT, FEAR_FROM = 1.5, 40
OWNED = 20


def matters(a):
    """Whether potions could be on their mind at all."""
    return a["health"] < 70 or a["fear"] >= FEAR_FROM


def count(n):
    return f"{n} healing potion{'s' * (n != 1)}"


def blocked(view):
    # Being unhurt does not stop anyone. It only means that the potion heals nothing.
    if not view.attributes.get("potions"):
        return "you have no healing potion"


def propose(view, goal=None):
    if blocked(view):
        return ()
    return (Action(KIND, view.actor, MINUTES, {Need.SURVIVAL: HEALS}, 0, EFFECTS, view.location),)
