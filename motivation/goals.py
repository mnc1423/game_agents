"""Retain unfinished personal goals across interruptions and saves."""
from dataclasses import dataclass
from enum import StrEnum, auto

from simulation.events import Perspective
from .desires import Desire


class Status(StrEnum):
    ACTIVE = auto()
    PAUSED = auto()
    COMPLETED = auto()
    ABANDONED = auto()
    EXPIRED = auto()


@dataclass(frozen=True)
class Goal:
    goal_id: str
    owner: str
    objective: str
    motivation: Desire
    expires_at: int | None = None
    progress: int = 0
    status: Status = Status.ACTIVE


def review(view: Perspective, goals: tuple[Goal, ...],
           desires: tuple[Desire, ...]) -> tuple[Goal, ...]:
    """Update goals, preserving progress and requiring a reason to interrupt."""
    raise NotImplementedError
