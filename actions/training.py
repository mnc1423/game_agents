"""Build competence through practice at the cost of time and energy."""
from motivation.goals import Goal
from motivation.needs import Need
from simulation.events import Perspective
from . import sickness, weather
from .base import Action

EFFECTS = {"fatigue": 20, "energy": -20, "pain": 3, "confidence": 4, "stress": -5}


def blocked(view):
    a = view.attributes
    if why := weather.closed(view, "training ground"):
        return why
    if why := sickness.weak(view):
        return why
    if a["health"] < 30 or a["fatigue"] >= 60 or a["energy"] < 30 or a["pain"] >= 50:
        return "you are too tired or hurt until you rest"


def propose(view: Perspective, goal: Goal | None = None) -> tuple[Action, ...]:
    if blocked(view):
        return ()
    return (Action("train", view.actor, 120, {Need.COMPETENCE: 30, Need.ACHIEVEMENT: 10}, 20, EFFECTS, "training ground"),)
