"""Whom someone likes to do each thing with, from how it went before. Kept apart from how they feel about the person."""
import json

from motivation.utility import APPEAL, SAME
from . import happenings

# How often before they have an opinion, and how long it lasts without doing it together again.
TIMES, LASTS = 2, 21*1440
# From here they like it with someone, and down from here they do not. The favorite must be ahead of everyone else.
LIKED, DISLIKED, AHEAD = 57, 43, 4
# How much the last times count. Older ones fade.
WEIGHT = 4
MOST = 5


def get(db, actor):
    row = db.execute("SELECT value FROM meta WHERE key=?", ("company:"+actor,)).fetchone()
    return json.loads(row[0]) if row else {}


def keen(a, kind):
    """How much someone is into an activity itself, whatever they need right now."""
    parts = APPEAL[kind](a)
    return sum(parts.get(key, 0) for key in ("interest", "personality", "duty"))


def went(db, actor, other, kind, minute, again):
    """How good it was with them, from 0 to 100. Someone who is into it, in a good mood and awake is good company."""
    from .perception import perspective
    keenness = {name: keen(perspective(db, name).attributes, kind) for name, in db.execute("SELECT name FROM characters ORDER BY rowid").fetchall() if name != actor}
    a = perspective(db, other).attributes
    value = 50 + max(-25, min(25, 2*(keenness[other] - sum(keenness.values())/len(keenness))))
    value += .3*(a["mood"]-50) - .3*max(0, max(a["fatigue"], a["sleepiness"])-60) - (8 if again else 0)
    return max(0, min(100, value + happenings.roll(db, "company", actor, other, kind, minute) % 21 - 10))


def shared(db, actor, other, kind, minute):
    """They did something together and saw it through."""
    if kind not in SAME:
        return
    known = get(db, actor)
    times, value, last = known.setdefault(SAME[kind], {}).get(other, (0, 50, None))
    new = went(db, actor, other, kind, minute, last is not None and minute-last < 1440)
    times += 1
    known[SAME[kind]][other] = [times, round(value + (new-value)/min(times, WEIGHT), 1), minute]
    db.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", ("company:"+actor, json.dumps(known)))


def opinions(db, actor, minute):
    """By activity, how good it is with each person they have an opinion about."""
    found = {kind: {name: value for name, (times, value, last) in people.items() if times >= TIMES and minute-last < LASTS} for kind, people in get(db, actor).items()}
    return {kind: people for kind, people in found.items() if people}


def favorite(people):
    """The one they like it best with, if someone stands out."""
    first, *rest = sorted(people, key=lambda name: (-people[name], name))
    return first if people[first] >= LIKED and (not rest or people[first]-people[rest[0]] >= AHEAD) else None


def favorites(db, actor, minute):
    """For each activity with a favorite, who it is."""
    return {kind: best for kind, people in opinions(db, actor, minute).items() if (best := favorite(people))}


def described(db, actor, minute, doing):
    known, lines = get(db, actor), []
    for kind, people in opinions(db, actor, minute).items():
        best = favorite(people)
        for name in sorted(people, key=lambda n: -people[n]):
            often = f"{doing[kind]} with {name} ({known[kind][name][0]} times so far)"
            if name == best:
                lines.append(f"You like {often}" + (", more than with anyone else you did it with." if len(people) > 1 else "."))
            elif people[name] >= LIKED:
                lines.append(f"You like {often}.")
            elif people[name] <= DISLIKED:
                lines.append(f"You did not enjoy {often}.")
    # The strongest say enough, and a prompt has little room.
    return sorted(lines, key=lambda line: "more than" not in line)[:MOST]
