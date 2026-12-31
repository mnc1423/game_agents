"""Compare outward signs at reunion with the last parting."""
import json

from actions.helping import signs
from .memory import ago


def meet(db, observer, subject, minute):
    from .helping import profile
    from .perception import asleep
    key = f"meeting:{observer}:{subject}"
    db.execute("DELETE FROM meta WHERE key=?", (key,))
    if asleep(db, observer):
        return
    row = db.execute("""SELECT minute,fact FROM observations WHERE observer=? AND subject=?
        AND source='seen' AND kind='signs' AND minute BETWEEN ? AND ?
        ORDER BY minute DESC,id DESC LIMIT 1""", (observer, subject, minute-2880, minute)).fetchone()
    if not row:
        row = db.execute("SELECT CAST(value AS INTEGER),'{}' FROM meta WHERE key=? AND CAST(value AS INTEGER) BETWEEN ? AND ?",
                         (f"clear:{observer}:{subject}", minute-2880, minute)).fetchone()
    if row:
        seen, fact = row
        before = json.loads(fact)
        now = signs(profile(db, subject))
        if before != now:
            db.execute("INSERT INTO meta VALUES (?,?)", (key, json.dumps([minute, seen, before, now])))


def changes(db, view, others):
    from .helping import profile
    notes = []
    for name in others:
        row = db.execute("SELECT value FROM meta WHERE key=?", (f"meeting:{view.actor}:{name}",)).fetchone()
        if not row:
            continue
        met, seen, before, then = json.loads(row[0])
        if view.minute-met >= 60 or view.minute-seen > 2880:
            continue
        now = signs(profile(db, name))
        when = ago(view.minute-seen)
        for key in dict.fromkeys([*then, *before]):
            old, new = before.get(key), then.get(key)
            if old == new or now.get(key) != new:
                continue
            if not old:
                notes.append(f"{name} did not look {new} when you last saw them, {when}.")
            elif not new:
                notes.append(f"{name} looked {old} when you last saw them, {when}, and no longer does.")
            else:
                notes.append(f"{name} looked {old} when you last saw them, {when}.")
    return notes
