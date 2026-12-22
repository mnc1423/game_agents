"""Recover energy and reduce fatigue in a safe place."""
from motivation.goals import Goal
from simulation.events import Perspective
from .base import Action


def propose(view: Perspective, goal: Goal) -> tuple[Action, ...]:
    """Return feasible resting options, or an empty tuple if none qualify."""
    raise NotImplementedError
