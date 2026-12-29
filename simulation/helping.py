"""Who can be helped here, and what help leaves behind."""
import json

from actions.helping import AIDS, signs
from .clock import Clock
from .events import Event
from .perception import nearby, record

# The same help does nothing more for someone until this has passed.
HELP_AGAIN = 240
REFUSED = 360


def profile(db, name):
    return json.loads(db.execute("SELECT profile FROM characters WHERE name=?", (name,)).fetchone()[0])


def occupied(db):
    """Those asleep, or in the middle of giving or getting help."""
    return {n for n, in db.execute("""SELECT actor FROM events WHERE done=0
                                      AND kind IN ('rest','tend','tended','feed','fed')""")}


def needs(db, actor):
    """Each visible need of the people here, as (name, aid, why it cannot be helped now or None)."""
    me, minute, busy = profile(db, actor), Clock(db).minute, occupied(db)
    refused = {n for n, in db.execute("""SELECT other FROM observations WHERE observer=? AND subject=? AND source='self'
                                         AND kind IN ('refused','unaided') AND minute>? AND minute<=?""",
                                      (actor, actor, minute-REFUSED, minute))}
    for name in nearby(db, me["location"]):
        if name == actor:
            continue
        had = {k for k, in db.execute("SELECT kind FROM events WHERE actor=? AND minute>?", (name, minute-HELP_AGAIN))}
        asleep = db.execute("SELECT 1 FROM events WHERE actor=? AND kind='rest' AND done=0", (name,)).fetchone()
        for aid in signs(profile(db, name)):
            yield name, aid, ("they are asleep, which already heals and eases tiredness" if asleep else
                              "someone is helping or being helped" if name in busy or actor in busy else
                              "they had this help in the last few hours" if AIDS[aid] in had else
                              "they turned you down a while ago" if name in refused else
                              "you are too badly hurt yourself" if me["health"] < 30 else None)


def helpable(db, actor):
    """The help this NPC could offer each person here now. Only visible needs count."""
    found = {}
    for name, aid, obstacle in needs(db, actor):
        if not obstacle:
            found.setdefault(name, []).append(aid)
    return found


def complete(db, event):
    """Both remember the help. Each step up is smaller than the last."""
    helper, other = event.actor, event.target
    record(db, Event(event.event_id+":done", event.minute, "aided", other, event.location, helper))
    for source, target, gains in ((other, helper, dict(trust=5, friendship=5)), (helper, other, dict(friendship=2))):
        for key, most in gains.items():
            old, = db.execute("SELECT json_extract(bond,'$.'||?) FROM relations WHERE source=? AND target=?",
                              (key, source, target)).fetchone()
            db.execute("UPDATE relations SET bond=json_set(bond,'$.'||?,?) WHERE source=? AND target=?",
                       (key, old + round(most*(100-old)/100), source, target))
