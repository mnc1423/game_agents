"""Build competence through practice at the cost of time and energy."""
from motivation.goals import Goal
from simulation.events import Perspective
from .base import Action


def propose(view: Perspective, goal: Goal) -> tuple[Action, ...]:
    """Return feasible training options, or an empty tuple if none qualify."""
    raise NotImplementedError
