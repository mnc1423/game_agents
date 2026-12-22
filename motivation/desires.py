"""Translate needs into character-specific priorities."""
from dataclasses import dataclass
from typing import Mapping

from simulation.events import Perspective
from .needs import Need


@dataclass(frozen=True)
class Desire:
    need: Need
    priority: float
    reason: str
    target: str | None = None


def prioritize(view: Perspective, needs: Mapping[Need, int]) -> tuple[Desire, ...]:
    """Weight urgency using traits, known relationships and relevant memories."""
    raise NotImplementedError
