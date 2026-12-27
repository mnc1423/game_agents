"""Pursue curiosity when suitable study materials are available."""
from motivation.goals import Goal
from motivation.needs import Need
from simulation.events import Perspective
from .base import Action

EFFECTS = {"fatigue": 10, "energy": -10, "sleepiness": 5, "confidence": 2, "motivation": 3}


def propose(view: Perspective, goal: Goal | None = None) -> tuple[Action, ...]:
    a = view.attributes
    if a["health"] > 0 and a["fatigue"] < 70 and a["energy"] >= 20:
        return (Action("study", view.actor, 120, {Need.CURIOSITY: 30, Need.COMPETENCE: 10}, 10, EFFECTS, "library"),)
    return ()
