"""Pursue curiosity when suitable study materials are available."""
from motivation.goals import Goal
from simulation.events import Perspective
from .base import Action


def propose(view: Perspective, goal: Goal) -> tuple[Action, ...]:
    """Return feasible studying options, or an empty tuple if none qualify."""
    raise NotImplementedError
