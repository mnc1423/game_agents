"""How the invitations between two people went lately. One record for both of them, which every new answer updates."""
import json

from .events import phrase
from .memory import ago

# Older answers no longer count, so nobody carries a refusal around forever.
LASTS = 7 * 1440
KEPT = 12
WORDS = 120
TIMES = {1: "once", 2: "twice"}


def get(db, asker):
    """By the person who was asked: when, for what, their answer (yes, later or no) and what they said."""
    row = db.execute("SELECT value FROM meta WHERE key=?", ("invited:"+asker,)).fetchone()
    return json.loads(row[0]) if row else {}


def answered(db, asker, other, kind, answer, words, minute):
    known = get(db, asker)
    known[other] = [entry for entry in known.get(other, []) if minute-entry[0] < LASTS][1-KEPT:] + [[minute, kind, answer, words[:WORDS]]]
    db.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", ("invited:"+asker, json.dumps(known)))


def times(n):
    return TIMES.get(n, f"{n} times")


def told(asker, other, entries, minute):
    """The record in words, seen by one of the two: "you" is either the asker or the other. Only refusals make it worth a line."""
    entries = [entry for entry in entries if minute-entry[0] < LASTS]
    if not any(answer == "no" for _, _, answer, _ in entries):
        return None
    mine, they = other == "you", "You" if other == "you" else "They"
    counts = [f"{word} {times(n)}" for word, n in ((w, sum(e[2] == w for e in entries)) for w in ("yes", "later", "no")) if n]
    text = (f"In the last {LASTS//1440} days {asker} invited {other} to do something together {times(len(entries))}. " if asker != "you" else
            f"In the last {LASTS//1440} days you invited {other} to do something together {times(len(entries))}. ")
    text += f"{they} said " + (" and ".join([", ".join(counts[:-1]), counts[-1]]) if counts[1:] else counts[0]) + "."
    when, kind, _, words = next(entry for entry in reversed(entries) if entry[2] == "no")
    text += f" The last no was {ago(minute-when)}, when {asker} wanted to {phrase(kind)}" + (f". {'Your' if mine else 'Their'} words: \"{words}\"" if words else ".")
    if entries[-1][2] != "no":
        text += f" Since then {'you' if mine else 'they'} said {entries[-1][2]}, {ago(minute-entries[-1][0])}."
    return text


def described(db, actor, minute, partner=None):
    """What the notes say about it, for the asker as well as for whoever was asked."""
    names = [name for name, in db.execute("SELECT name FROM characters ORDER BY rowid") if name != actor and partner in (None, name)]
    mine = get(db, actor)
    found = [told("you", name, mine.get(name, []), minute) for name in names]
    found += [told(name, "you", get(db, name).get(actor, []), minute) for name in names]
    return [text for text in found if text]
