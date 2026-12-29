"""Bad news from home. Only the one who got the letter knows what it said, until they tell someone."""
from actions import grieving
from .celebrations import shift
from .events import Observation
from .memory import ago


def deliver(db, name, minute, which):
    from . import reviews
    from .perception import save
    fact = f"{name} got a letter from home: " + grieving.LETTERS[which % len(grieving.LETTERS)].format(name)
    save(db, name, Observation(f"letter:{name}:{minute}", minute, "self", "letter", name, None, "", fact))
    db.execute("UPDATE characters SET profile=json_set(profile,'$.grief',?) WHERE name=?", (grieving.STARTS, name))
    for key, delta in grieving.SHOCK.items():
        shift(db, name, key, delta)
    reviews.schedule(db, name, "letter", name, "You have just received bad news from home.")


def told(db, teller):
    """Putting it into words makes it a little lighter."""
    shift(db, teller, "grief", -grieving.TELLING)


def latest(db, actor, owner):
    return db.execute("SELECT id,minute,fact FROM observations WHERE observer=? AND kind='letter' AND subject=? ORDER BY minute DESC,id DESC LIMIT 1",
                      (actor, owner)).fetchone()


def described(db, actor, a, minute, looks):
    """Their own news and who knows of it. About others, only that something seems wrong."""
    notes = []
    if a.get("grief") and (row := latest(db, actor, actor)):
        text = row[2][len(actor):].replace(actor, "you")
        knows = [other for other, in db.execute("SELECT other FROM observations WHERE observer=? AND kind='told' AND fact=? ORDER BY id", (actor, str(row[0])))]
        notes.append(f"You{text}. It came {ago(minute-row[1])} and you are grieving. "
                     + (f"You have told {' and '.join(knows)}." if knows else "Nobody here knows, because you have told nobody."))
    for name, signs in looks.items():
        if "comfort" in signs and not latest(db, actor, name):
            notes.append(f"You do not know why {name} looks {signs['comfort']}.")
    return notes
