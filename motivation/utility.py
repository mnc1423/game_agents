"""Explain how candidate activities compare for one character."""
from dataclasses import dataclass
from typing import Mapping

from actions.base import Action
from simulation.events import Perspective
from .goals import Goal
from .needs import Need


@dataclass(frozen=True)
class Score:
    action: Action
    total: float
    contributions: Mapping[str, float]


def score(view: Perspective, goal: Goal, needs: Mapping[Need, int], action: Action) -> Score:
    """Combine expected relief, preferences, social effects, costs and recent repetition."""
    raise NotImplementedError
