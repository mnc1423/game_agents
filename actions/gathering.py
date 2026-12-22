"""Collect accessible resources while accounting for travel and fatigue."""
from motivation.goals import Goal
from simulation.events import Perspective
from .base import Action


def propose(view: Perspective, goal: Goal) -> tuple[Action, ...]:
    """Return feasible gathering options, or an empty tuple if none qualify."""
    raise NotImplementedError
