"""Stay up and guard the camp after a theft. A thief who comes back is caught, one who finds anyone else awake turns away."""
from motivation.needs import Need
from . import sickness
from .base import Action

KIND = "keep watch"
PLACE = "camp"
MINUTES = 180
EFFECTS = {"fatigue": 6, "energy": -6}
MOST_FATIGUE = 80

# Thefts stay on people's minds this long.
FRESH = 3 * 1440
# A party member only considers stealing with fewer coins than this, or none and very hungry.
POOR = 4
HUNGRY = 60
TAKES = 10

# How strongly each factor influences a choice without a model.
WORRY = 15
CAUTION_WEIGHT = .7
DUTY_WEIGHT = .7


def blocked(view):
    if not view.attributes.get("stolen") or view.attributes.get("solved"):
        return
    if why := sickness.weak(view):
        return why
    if view.attributes["fatigue"] >= MOST_FATIGUE:
        return "too tired to stay alert until you rest"


def propose(view, goal=None):
    if not view.attributes.get("stolen") or view.attributes.get("solved") or blocked(view):
        return ()
    return (Action(KIND, view.actor, MINUTES, {Need.SAFETY: 10}, 6, EFFECTS, PLACE),)
