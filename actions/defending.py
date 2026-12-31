"""Prepare for an attack on the camp, and what anyone there can do once it begins."""
from motivation.needs import Need
from . import sickness
from .base import Action

PLACE = "camp"
FOES = ("wolves", "bandits")
# Tracks in the forest come this long before the attack.
WARNING = 6 * 60
LASTS = 30
# Whoever hides decides again this often. Those who fight or run see it through.
SLOT = 10
REMEMBERED = 12 * 60
PREPARE = "prepare defenses"
DEFEND, HIDE, FLEE = "defend", "hide", "flee"
READY = 2
MOST_FATIGUE = 75

# How the fight is decided.
WEAKEST, STRONGEST = 90, 130
BARRICADE = 30
GUARDING = .7
LOWEST = 15


class Prepare:
    EFFECTS = {"fatigue": 10, "energy": -10}

    def blocked(self, view):
        a = view.attributes
        if not a.get("tracks"):
            return
        if why := sickness.weak(view):
            return why
        if a.get("defenses", 0) >= READY:
            return "the defenses are ready"
        if a["fatigue"] >= MOST_FATIGUE or a["energy"] < 10:
            return "too tired to build until you rest"

    def propose(self, view, goal=None):
        if not view.attributes.get("tracks") or self.blocked(view):
            return ()
        return (Action(PREPARE, view.actor, 90, {Need.SAFETY: 20}, 10, self.EFFECTS, PLACE),)


class Response:
    """Open to anyone at camp from the moment the attack begins until it is over."""

    def __init__(self, kind, effects, place=PLACE):
        self.kind, self.EFFECTS, self.place = kind, effects, place

    def propose(self, view, goal=None):
        raid = view.attributes.get("raid")
        if not raid:
            return ()
        return (Action(self.kind, view.actor, min(raid["ends"]-view.minute, SLOT if self.kind == HIDE else LASTS), {Need.SAFETY: 10}, 0, self.EFFECTS, self.place),)


prepare = Prepare()
RESPONSES = {DEFEND: Response(DEFEND, dict(fatigue=15, energy=-15, stress=10)),
             HIDE: Response(HIDE, dict(stress=5)),
             FLEE: Response(FLEE, dict(fatigue=10, energy=-10, stress=10), "inn")}


def power(a):
    """What one person adds to the defense, up to 100."""
    return .4*a["combat"] + .2*a["courage"] + .2*a["energy"] + .2*a["health"]
