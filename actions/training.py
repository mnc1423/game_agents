"""Build competence through practice at the cost of time and energy."""
from motivation.goals import Goal
from motivation.needs import Need
from simulation.events import Perspective
from .base import Action

EFFECTS = {"fatigue": 20, "energy": -20, "pain": 3, "confidence": 4, "stress": -5}


def propose(view: Perspective, goal: Goal | None = None) -> tuple[Action, ...]:
    a = view.attributes
    if a["health"] >= 30 and a["fatigue"] < 60 and a["energy"] >= 30 and a["pain"] < 50:
        return (Action("train", view.actor, 120, {Need.COMPETENCE: 30, Need.ACHIEVEMENT: 10}, 20, EFFECTS, "training ground"),)
    return ()
