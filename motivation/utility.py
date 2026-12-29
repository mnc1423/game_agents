"""Explain how feasible activities compare for one character."""
import hashlib
import json
from dataclasses import dataclass
from typing import Mapping

IDLE_BELOW = 15


@dataclass(frozen=True)
class Score:
    kind: str
    total: int
    parts: Mapping[str, int]
    place: str = "camp"


def regard(bond):
    return bond["trust"] + bond["friendship"] - 100 - 2*bond["resentment"]


def rest(a):
    tired = max(a["fatigue"], a["sleepiness"], 100 - a["energy"], 100 - a["health"])
    return dict(need=.7*tired + .1*a["stress"] + .1*a["pain"],
                feelings=.1*a["sadness"] + .1*a["anxiety"])


def drive(a):
    return .1*(a["motivation"]-50) - .1*a["sadness"] - .1*a["fear"]


def study(a):
    return dict(interest=.25*a["curiosity"] + .25*a["knowledge"],
                personality=.3*a["caution"] + .1*a["compassion"],
                growth=.1*(100-a["confidence"]), feelings=drive(a) - .15*a["anger"])


def train(a):
    return dict(interest=.25*a["combat"] + .25*a["courage"],
                personality=.3*a["pride"] + .2*a["duty"],
                growth=.1*(100-a["confidence"]), feelings=drive(a) + .15*a["anger"] + .1*a["excitement"])


# What draws an NPC to each activity. Every activity needs its own entry.
APPEAL = dict(rest=rest, study=study, train=train)


def score(view, action, recent) -> Score:
    a = view.attributes
    kind = action.kind
    parts = APPEAL[kind](a)
    if kind != "rest":
        parts["cost"] = -(action.cost/100)*a["fatigue"]
        parts["repeat"] = -5*recent.count(kind)
    parts = {key: round(value) for key, value in parts.items() if round(value)}
    tenths = 0
    for memory in view.memories:
        if memory.kind != "whereabouts" or memory.place != action.place:
            continue
        tenths += regard(view.relationships[memory.subject]) + 10 * view.warmth.get(memory.subject, 0)
    company = round(max(-20, min(10, tenths/10)))
    if company:
        parts["company"] = company
    return Score(kind, sum(parts.values()), parts, action.place)


def choose(scores, seed, actor, minute):
    top = max((s.total for s in scores), default=0)
    candidates = [s for s in scores if s.total >= max(IDLE_BELOW, top-5)]
    if len(candidates) < 2:
        return (candidates[0].kind if candidates else None), {}
    impulses = {}
    for s in candidates:
        data = json.dumps([seed, "activity", actor, minute, s.kind])
        impulses[s.kind] = int(hashlib.sha256(data.encode()).hexdigest(), 16) % 11 - 5
    winner = min(candidates, key=lambda s: (-s.total-impulses[s.kind], -s.total, s.kind))
    return winner.kind, impulses
