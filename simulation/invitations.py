"""How the last invitation between two people went. One record for both of them, which every new answer updates.

The notes hold only the latest answer: with a count of refusals a model refuses far more, even days later. lab/invitations.py measures it."""
import json

from .events import phrase
from .memory import ago

# Older answers no longer count, so nobody carries a refusal around forever.
LASTS = 7 * 1440
WORDS = 120


def get(db, asker):
    """By the person who was asked: when, for what, their answer (yes, later or no) and what they said."""
    row = db.execute("SELECT value FROM meta WHERE key=?", ("invited:"+asker,)).fetchone()
    return json.loads(row[0]) if row else {}


def answered(db, asker, other, kind, answer, words, minute):
    known = get(db, asker)
    known[other] = [entry for entry in known.get(other, []) if minute-entry[0] < LASTS] + [[minute, kind, answer, words[:WORDS]]]
    db.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", ("invited:"+asker, json.dumps(known)))


def told(asker, other, entries, minute):
    """The latest answer in words, seen by one of the two: "you" is either the asker or the other. Only a refusal is worth a line."""
    when, kind, answer, words = entries[-1] if entries else (0, "", "", "")
    if answer != "no" or minute-when >= LASTS:
        return None
    mine = other == "you"
    return (f"{asker[0].upper()+asker[1:]} last asked {other} to {phrase(kind)} {ago(minute-when)}. {'You' if mine else 'They'} said no."
            + (f" {'Your' if mine else 'Their'} words: \"{words}\"" if words else ""))


def described(db, actor, minute, partner=None):
    """What the notes say about it, for the asker as well as for whoever was asked."""
    names = [name for name, in db.execute("SELECT name FROM characters ORDER BY rowid") if name != actor and partner in (None, name)]
    mine = get(db, actor)
    found = [told("you", name, mine.get(name, []), minute) for name in names]
    found += [told(name, "you", get(db, name).get(actor, []), minute) for name in names]
    return [text for text in found if text]
