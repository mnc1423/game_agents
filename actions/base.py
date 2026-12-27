"""Shared proposal for scoring a feasible activity before execution."""
from dataclasses import dataclass
from typing import Mapping

from motivation.needs import Need


@dataclass(frozen=True)
class Action:
    kind: str
    actor: str
    duration_minutes: int
    expected_relief: Mapping[Need, int]
    cost: float
    effects: Mapping[str, int]
    place: str
    target: str | None = None
    cooldown_minutes: int = 0
