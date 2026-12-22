"""Seek company from an available partner within the conversation budget."""
from motivation.goals import Goal
from simulation.events import Perspective
from .base import Action


def propose(view: Perspective, goal: Goal) -> tuple[Action, ...]:
    """Return feasible socializing options, or an empty tuple if none qualify."""
    raise NotImplementedError
