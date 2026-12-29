"""One NPC's private knowledge graph. People are the points and each observation is a link between two of them.

The observations table holds the links: what happened, who was involved, when, and how this NPC knows.
Nothing here reads another NPC's links, except to hand over news that is told aloud.
"""
import re

from .events import Observation
from .memory import DAY, ago, episodes, memory_text
from .perception import save, tell

# News, and the words that give it away when said aloud.
NEWSWORTHY = {"betrayed": "betray", "rescued": "rescue|saved", "failure": "fail", "success": "succe|won",
              "repair": "apolog", "avoided": "walked out|avoid", "aided": "looked after|treated|tended|cooked for|helped",
              "refused": "refuse|turned .*(down|away)|not want to talk"}
PROMISE_LASTS = 2 * DAY


def near(e, people):
    """Whether a memory is linked to these people: they were part of it, or they told it."""
    return bool({e.subject, e.other, e.source.removeprefix("told:")} & set(people))


def promise(db, actor, other, kind, minute, place, key):
    for name, partner in ((actor, other), (other, actor)):
        save(db, name, Observation(key, minute, "self", "promised", name, partner, place, kind))


def open_promises(db, actor, minute):
    """Plans made for later and not yet carried out, newest first, as (person, activity, minute)."""
    return db.execute("""
            SELECT p.other,p.fact,p.minute FROM observations p WHERE p.observer=? AND p.kind='promised'
            AND p.minute BETWEEN ? AND ? AND NOT EXISTS (SELECT 1 FROM observations d WHERE d.observer=p.observer
                AND d.kind=p.fact AND d.source='self' AND d.other=p.other AND d.minute>p.minute)
            ORDER BY p.minute DESC,p.id DESC""", (actor, minute-PROMISE_LASTS, minute)).fetchall()


def promises(db, actor, minute):
    found = {}
    for other, kind, made in open_promises(db, actor, minute):
        found.setdefault((other, kind), f"You and {other} said {ago(minute-made)} that you would {kind} together later. "
                                        "You have not done it yet.")
    return list(found.values())[:3]


def keep(db, event):
    """Doing the promised thing side by side for an hour keeps the promise, even without agreeing again."""
    begun = int(event.event_id.rsplit(":", 1)[1])
    for other, kind, made in open_promises(db, event.actor, event.minute):
        if kind != event.kind:
            continue
        for key, end, done in db.execute("SELECT event_id,minute,done FROM events WHERE actor=? AND kind=? AND location=?",
                                         (other, kind, event.location)).fetchall():
            shared = (end if done else event.minute) - max(begun, made, int(key.rsplit(":", 1)[1]))
            if shared >= 60:
                for name, partner in ((event.actor, other), (other, event.actor)):
                    save(db, name, Observation(event.event_id+":kept", event.minute, "self", kind, name, partner,
                                               event.location, "kept a promise"))
                break


def untold(db, actor, other, minute):
    """What this NPC knows that the other was not part of and has not heard from them, strongest first."""
    told = {fact for fact, in db.execute(
        "SELECT fact FROM observations WHERE observer=? AND kind='told' AND other=?", (actor, other))}
    found = [e for e in episodes(db, actor, minute)
             if e.kind in NEWSWORTHY and not near(e, [other]) and str(e.id) not in told and e.strength >= 10]
    return sorted(found, key=lambda e: -e.strength)


def news(db, actor, other, minute, limit=2):
    """What to offer as something to tell, by observation ID."""
    return {e.id: memory_text(actor, e) for e in untold(db, actor, other, minute)[:limit]}


def mentioned(db, actor, other, minute, words):
    """News given away in a spoken line: it names everyone else involved and what happened."""
    return {e.id for e in untold(db, actor, other, minute)
            if all(name in words for name in {e.subject, e.other} - {actor}) and re.search(NEWSWORTHY[e.kind], words, re.I)}


def share(db, actor, other, observation, minute, place):
    tell(db, actor, other, observation)
    save(db, actor, Observation(f"told:{observation}:{other}", minute, "self", "told", actor, other, place, str(observation)))
