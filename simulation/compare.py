"""Two runs from the same save with one difference. Both are copies in memory, so the save is only read. Scores decide in both."""
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from multiprocessing import get_context
import os
import re
import sqlite3

import world
from . import happenings
from .activities import advance, autonomous, set_auto
from .clock import Clock
from .consequences import EFFECTS
from .events import at
from .memory import KINDS

DAYS = (1, 3, 7, 14)
# How many pairs, each with its own luck, show what the difference does whatever the dice say.
ROLLS, ROLLED_DAYS = 8, 7
WORKERS = min(4, max(1, (os.cpu_count() or 2)//2))
EVERYONE = "Everyone"
STEP = 180
METERS = ("hunger", "mood", "stress", "energy", "health")
FEELINGS = ("trust", "friendship", "resentment")
# The memories worth listing, from getting lost to betrayals.
NOTABLE = 45


def check(change, days, rolls):
    if days not in DAYS or type(days) is not int or type(rolls) is not bool:
        raise ValueError(f"Expected {', '.join(map(str, DAYS))} days.")
    if rolls and days > ROLLED_DAYS:
        raise ValueError(f"Repeating with other dice is possible for up to {ROLLED_DAYS} days.")
    if not isinstance(change, dict) or not (set(change) == {"event"} and isinstance(change["event"], str) or
            set(change) == {"actor", "trait", "value"} and change["actor"] in tuple(world.PROFILES) and change["trait"] in world.TRAITS
            and type(change["value"]) is int and 0 <= change["value"] <= 100):
        raise ValueError("Expected an event, or a character, a trait and a value from 0 to 100.")


def alter(db, change):
    if "event" in change:
        return happenings.trigger(db, change["event"])
    actor, trait, value = change["actor"], change["trait"], change["value"]
    graph = world.load(db)
    if graph.nodes[actor][trait] == value:
        raise ValueError(f"{actor}'s {trait.replace('_', ' ')} is already {value}.")
    world.apply_change(db, graph, dict(kind="edit", actor=actor, target=next(n for n in graph if n != actor), values={trait: value}))


def copy(source, luck=0):
    db = sqlite3.connect(":memory:")
    source.backup(db)
    with db:
        if luck:
            db.execute("UPDATE meta SET value=value||? WHERE key='seed'", (f"-{luck}",))
        if not autonomous(db):
            set_auto(db, True)
    return db


def run(db, days):
    """Play the days and return how each meter was on the way."""
    begun = Clock(db).minute
    seen = {}
    for minute in range(begun+STEP, begun+days*1440+1, STEP):
        advance(db, minute)
        for name, attrs in world.load(db).nodes.items():
            for key in METERS:
                seen.setdefault((name, key), []).append(attrs[key])
    return seen


def activities(db, begun):
    """What each character did since then, in order."""
    done = {name: [] for name in world.PROFILES}
    for key, end, kind, actor, place in db.execute("SELECT event_id,minute,kind,actor,location FROM events ORDER BY seq"):
        if actor in done and kind in EFFECTS and (start := int(key.rsplit(":", 1)[1])) >= begun:
            done[actor].append((start, end, kind, place))
    until = Clock(db).minute
    for name, items in done.items():
        items.sort()
        # Something cut short ends when the next thing begins.
        done[name] = [(start, min(end, until, items[i+1][0] if i+1 < len(items) else until), kind, place) for i, (start, end, kind, place) in enumerate(items)]
    return done


def reason(db, actor, minute):
    """What they chose then and its scores, as the journal has them. A chat they chose may have led to something else."""
    stamp = f"Day {minute//1440+1} {minute//60%24:02d}:{minute%60:02d} · {actor} chose "
    row = db.execute("SELECT note FROM journal WHERE actor=? AND substr(note,1,?)=? ORDER BY id DESC LIMIT 1", (actor, len(stamp), stamp)).fetchone()
    if not row:
        return None
    _, choice, scores = row[0].split(" · ", 2)
    return dict(chose=choice.removeprefix(actor+" chose "), scores=", ".join(re.split(r", (?![^(]*\))", scores)[:4]))


def splits(pair, done):
    """For each character, the first thing they did differently."""
    found = []
    for name in world.PROFILES:
        lists = [runs[name] for runs in done]
        same = 0
        # When something began, what it was and where. How long it took shows in what follows.
        while all(same < len(items) for items in lists) and lists[0][same][::2] + lists[0][same][3:] == lists[1][same][::2] + lists[1][same][3:]:
            same += 1
        sides = [items[same] if same < len(items) else None for items in lists]
        if any(sides):
            found.append(dict(actor=name, minute=min(s[0] for s in sides if s), sides=[
                side and dict(minute=side[0], kind=side[2], place=at(side[3]), why=reason(db, name, side[0])) for db, side in zip(pair, sides)]))
    return sorted(found, key=lambda split: split["minute"])


def notable(db, begun):
    return {fact: minute for minute, kind, fact in db.execute(
        "SELECT minute,kind,fact FROM observations WHERE minute>=? AND source='self' AND kind!='plan' ORDER BY minute DESC,id DESC", (begun,)) if KINDS.get(kind, (0,))[0] >= NOTABLE}


def measures(db, seen, done):
    """Everything that can be compared as a number, by who and what."""
    graph = world.load(db)
    found = {}
    for name, attrs in graph.nodes.items():
        for key in METERS:
            values = seen[name, key]
            found[name, "average "+key] = round(sum(values)/len(values), 1)
        found[name, "highest hunger"] = max(seen[name, "hunger"])
        found[name, "coins at the end"] = attrs["coins"]
        for start, end, kind, _ in done[name]:
            found[name, "hours: "+kind] = found.get((name, "hours: "+kind), 0) + (end-start)/60
    # An event picks different people when the dice differ, so what it does to the whole party counts too.
    for key in dict.fromkeys(what for _, what in found):
        values = [found.get((name, key), 0) for name in graph]
        found[EVERYONE, key] = sum(values) if key.startswith("hours") or key.startswith("coins") else max(values) if key.startswith("highest") else round(sum(values)/len(values), 2)
    for key in FEELINGS:
        found[EVERYONE, key] = round(sum(bond[key] for *_, bond in graph.edges(data=True))/graph.number_of_edges(), 2)
    for source, target, bond in graph.edges(data=True):
        for key in FEELINGS:
            found[f"{source} → {target}", key] = bond[key]
    return found


def rows(first, second):
    return [dict(who=who, what=what, values=[round(first.get((who, what), 0), 1), round(second.get((who, what), 0), 1)])
            for who, what in dict.fromkeys([*first, *second])]


def pair_of(source, change, days, luck=0):
    pair = [copy(source, luck), copy(source, luck)]
    try:
        begun = Clock(pair[0]).minute
        with pair[1]:
            alter(pair[1], change)
        seen = [run(db, days) for db in pair]
        done = [activities(db, begun) for db in pair]
        return pair, begun, done, [measures(*side) for side in zip(pair, seen, done)]
    except BaseException:
        for db in pair:
            db.close()
        raise


def another(data, change, days, luck):
    """One more pair, in a process of its own. None if with these dice the event has nobody to happen to."""
    with closing(sqlite3.connect(":memory:")) as source:
        source.deserialize(data)
        try:
            pair, _, _, numbers = pair_of(source, change, days, luck)
        except ValueError:
            return None
        for db in pair:
            db.close()
        return numbers


def steady(pairs):
    """What moved the same way in every pair, with the average of each side."""
    found = []
    for who, what in dict.fromkeys(key for pair in pairs for side in pair for key in side):
        sides = [[side.get((who, what), 0) for side in pair] for pair in pairs]
        gaps = [b-a for a, b in sides]
        if min(gaps) > 0 or max(gaps) < 0:
            found.append(dict(who=who, what=what, values=[round(sum(side)/len(sides), 1) for side in zip(*sides)]))
    return found


def compare(path, change, days, rolls=False):
    check(change, days, rolls)
    with closing(sqlite3.connect(":memory:")) as source:
        with closing(sqlite3.connect(path)) as save:
            save.backup(source)
        pair, begun, done, numbers = pair_of(source, change, days)
        try:
            facts = [notable(db, begun) for db in pair]
            result = dict(begun=begun, ended=Clock(pair[0]).minute, was_on=autonomous(source), splits=splits(pair, done), rows=rows(*numbers),
                          only=[[dict(minute=minute, fact=fact) for fact, minute in sorted(mine.items(), key=lambda item: item[1]) if fact not in other]
                                for mine, other in (facts, facts[::-1])])
        finally:
            for db in pair:
                db.close()
        if rolls:
            data = source.serialize()
            with ProcessPoolExecutor(WORKERS, mp_context=get_context("spawn")) as pool:
                pairs = [numbers, *filter(None, pool.map(another, *zip(*((data, change, days, luck) for luck in range(1, ROLLS)))))]
            result |= dict(pairs=len(pairs), steady=steady(pairs) if len(pairs) > 1 else [], measured=len({key for pair in pairs for side in pair for key in side}))
        return result
