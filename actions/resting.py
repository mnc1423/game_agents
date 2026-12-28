"""Recover energy and reduce fatigue in a safe place."""
from world import EVENTS
from motivation.goals import Goal
from motivation.needs import Need
from simulation.events import Perspective
from .base import Action

EFFECTS = EVENTS["rest"][1]


def propose(view: Perspective, goal: Goal | None = None) -> tuple[Action, ...]:
    a = view.attributes
    if a["fatigue"] > 0 or a["sleepiness"] > 0 or a["energy"] < 100 or a["pain"] > 0 or a["health"] < 100:
        return tuple(Action("rest", view.actor, 240, {Need.REST: 40}, 0, EFFECTS, place)
                     for place in ("camp", "inn"))
    return ()
