"""Separate world events from information available to one character."""
from dataclasses import dataclass, field
from typing import Mapping

from .memory import KINDS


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
    warmth: Mapping[str, int] = field(default_factory=dict)


def called(place):
    return place if place in ("camp", "town") else "the " + place


def phrase(kind):
    """An activity as it reads in a sentence: we agreed to ... together."""
    return {"repair bridge": "repair the bridge", "meet traveler": "meet the traveler", "attend festival": "go to the festival", "explore": "explore the forest"}.get(kind, kind)


def at(place):
    return ("in " if place in ("town", "deep forest") else "at ") + called(place)


def whereabouts(name, place):
    return f"{name} is {at(place)}"


def perceive(event: Event, observer: Perspective) -> Observation | None:
    """Return only what the observer witnessed or learned through a report."""
    if observer.actor in (event.actor, event.target):
        source = "self"
    elif observer.location == event.location:
        source = "seen"
    else:
        return None
    if event.kind in KINDS:
        fact = KINDS[event.kind][2].format(a=event.actor, b=event.target)
        if event.kind in ("betrayed", "rescued"):
            fact = f"{event.actor} was {event.kind} by {event.target}"
    else:
        fact = whereabouts(event.actor, event.location)
    return Observation(event.event_id, event.minute, source, event.kind, event.actor,
                       event.target, event.location, fact)
