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


def score(view, action, recent) -> Score:
    a = view.attributes
    kind = action.kind
    if kind == "rest":
        tired = max(a["fatigue"], a["sleepiness"], 100 - a["energy"], 100 - a["health"])
        parts = dict(need=.7*tired + .1*a["stress"] + .1*a["pain"])
        parts["feelings"] = .1*a["sadness"] + .1*a["anxiety"]
    else:
        if kind == "study":
            interest = .25*a["curiosity"] + .25*a["knowledge"]
            personality = .3*a["caution"] + .1*a["compassion"]
        else:
            interest = .25*a["combat"] + .25*a["courage"]
            personality = .3*a["pride"] + .2*a["duty"]
        parts = dict(interest=interest, personality=personality,
                     growth=.1*(100-a["confidence"]), cost=-(action.cost/100)*a["fatigue"],
                     repeat=-5*recent.count(kind))
        feelings = .1*(a["motivation"]-50) - .1*a["sadness"] - .1*a["fear"]
        if kind == "study":
            feelings -= .15*a["anger"]
        else:
            feelings += .15*a["anger"] + .1*a["excitement"]
        parts["feelings"] = feelings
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
