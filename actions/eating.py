"""Relieve hunger when the actor has access to food."""
from motivation.goals import Goal
from simulation.events import Perspective
from .base import Action


def propose(view: Perspective, goal: Goal) -> tuple[Action, ...]:
    """Return feasible eating options, or an empty tuple if none qualify."""
    raise NotImplementedError
