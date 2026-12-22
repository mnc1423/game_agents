"""Choose an action or allow idle time without calling the language model."""
from dataclasses import dataclass
from typing import Mapping

from simulation.events import Perspective
from .goals import Goal
from .needs import Need
from .utility import Score


@dataclass(frozen=True)
class Decision:
    chosen: Score | None
    ranked: tuple[Score, ...]
    reason: str


def plan(view: Perspective, goal: Goal | None, needs: Mapping[Need, int]) -> Decision:
    """Collect feasible proposals, respect cooldowns and resolve ties consistently."""
    raise NotImplementedError
