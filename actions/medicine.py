"""Take a dose of your own medicine, wherever you are."""
from motivation.needs import Need
from . import sickness
from .base import Action

KIND = "take medicine"
MINUTES = 30
EFFECTS = {"illness": -sickness.MEDICINE}


def blocked(view):
    if not view.attributes.get("illness"):
        return "you are not sick"
    if not view.attributes.get("medicine"):
        return "you have no medicine"


def propose(view, goal=None):
    if blocked(view):
        return ()
    return (Action(KIND, view.actor, MINUTES, {Need.SURVIVAL: sickness.MEDICINE}, 0, EFFECTS, view.location),)
