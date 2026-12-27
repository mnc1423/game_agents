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
    kind: str
    subject: str
    other: str | None
    place: str
    fact: str


@dataclass(frozen=True)
class Perspective:
    actor: str
    minute: int
    location: str
    attributes: Mapping[str, int | str]
    relationships: Mapping[str, Mapping[str, int]]
    memories: tuple[Observation, ...] = ()


def whereabouts(name, place):
    article = "" if place == "camp" else "the "
    return f"{name} is at {article}{place}"


def perceive(event: Event, observer: Perspective) -> Observation | None:
    """Return only what the observer witnessed or learned through a report."""
    if observer.actor in (event.actor, event.target):
        source = "self"
    elif observer.location == event.location:
        source = "seen"
    else:
        return None
    if event.kind in ("betrayed", "rescued"):
        fact = f"{event.actor} was {event.kind} by {event.target}"
    else:
        fact = whereabouts(event.actor, event.location)
    return Observation(event.event_id, event.minute, source, event.kind, event.actor,
                       event.target, event.location, fact)
