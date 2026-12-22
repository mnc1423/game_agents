"""Offer aid to a known person in need while respecting prior refusals."""
from motivation.goals import Goal
from simulation.events import Perspective
from .base import Action


def propose(view: Perspective, goal: Goal) -> tuple[Action, ...]:
    """Return feasible helping options, or an empty tuple if none qualify."""
    raise NotImplementedError
