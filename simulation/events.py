"""Separate world events from information available to one character."""
from dataclasses import dataclass
from typing import Mapping


@dataclass(frozen=True)
class Event:
    event_id: str
    minute: int
    kind: str
    actor: str
    location: str
    target: str | None = None


@dataclass(frozen=True)
class Observation:
    event_id: str
    minute: int
    source: str
    fact: str


@dataclass(frozen=True)
class Perspective:
    actor: str
    minute: int
    location: str
    attributes: Mapping[str, int | str]
    relationships: Mapping[str, Mapping[str, int]]
    memories: tuple[Observation, ...] = ()


def perceive(event: Event, observer: Perspective) -> Observation | None:
    """Return only what the observer witnessed or learned through a report."""
    raise NotImplementedError
