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


def recent_aid(db, actor, minute):
    return {k for k, in db.execute("SELECT kind FROM events WHERE actor=? AND minute>?", (actor, minute-HELP_AGAIN))}


def refusals(db, actor, minute, kind):
    return {n for n, in db.execute("""SELECT other FROM observations WHERE observer=? AND subject=? AND source='self'
                                      AND kind IN ('refused',?) AND minute>? AND minute<=?""",
                                   (actor, actor, kind, minute-REFUSED, minute))}


def able_to_help(db, name):
    # A physical requirement checked by the simulation for both offers and requests.
    return profile(db, name)["health"] >= 30


def needs(db, actor):
    """Each visible need of the people here, as (name, aid, why it cannot be helped now or None)."""
    me, minute, busy = profile(db, actor), Clock(db).minute, occupied(db)
    refused = refusals(db, actor, minute, "unaided")
    able = able_to_help(db, actor)
    for name in nearby(db, me["location"]):
        if name == actor:
            continue
        had = recent_aid(db, name, minute)
        asleep = db.execute("SELECT 1 FROM events WHERE actor=? AND kind='rest' AND done=0", (name,)).fetchone()
        for aid in signs(profile(db, name)):
            yield name, aid, ("they are asleep, which already heals and eases tiredness" if asleep else
                              "someone is helping or being helped" if name in busy or actor in busy else
                              "they had this help in the last few hours" if AIDS[aid] in had else
                              "they turned you down a while ago" if name in refused else
                              "you are too badly hurt yourself" if not able else None)


def helpable(db, actor):
    """The help this NPC could offer each person here now. Only visible needs count."""
    found = {}
    for name, aid, obstacle in needs(db, actor):
        if not obstacle:
            found.setdefault(name, []).append(aid)
    return found


def requests(db, actor):
    """Only eligibility is visible. The helper decides whether to say yes."""
    me = profile(db, actor)
    aids = signs(me)
    if not aids:
        return {}
    busy = occupied(db)
    if actor in busy:
        return {}
    minute = Clock(db).minute
    had = recent_aid(db, actor, minute)
    available = [aid for aid in aids if AIDS[aid] not in had]
    rejected = refusals(db, actor, minute, "denied")
    return {name: available for name in nearby(db, me["location"])
            if available and name != actor and name not in busy and name not in rejected
            and able_to_help(db, name)}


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
