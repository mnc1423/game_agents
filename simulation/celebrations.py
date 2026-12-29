"""Who knows of the festival, who went with whom, and who was left out or stood up."""
import json

from actions import celebrating, weather
from motivation.utility import regard
from .events import Observation
from .visitors import get

KEY = "festival"


def notice(db, name, minute):
    """Everyone awake in town or at the inn hears of a coming festival."""
    from . import reviews
    from .perception import asleep, save
    coming = get(db, KEY)
    if not coming or minute >= coming["start"] + celebrating.LASTS or asleep(db, name):
        return
    place, = db.execute("SELECT json_extract(profile,'$.location') FROM characters WHERE name=?", (name,)).fetchone()
    start = coming["start"]
    if place in celebrating.ANNOUNCED and save(db, name, Observation(
            f"festival:{start}", minute, "seen", KEY, "", "", place, f"a festival was announced in town for the evening of day {start//1440+1}")):
        reviews.schedule(db, name, KEY, name, "You just heard that there will be a festival in town.")


def expected(db, actor, minute):
    """The opening of the festival this NPC knows of and has not been to, until it is over."""
    row = db.execute("SELECT event_id FROM observations WHERE observer=? AND kind='festival' ORDER BY minute DESC,id DESC LIMIT 1", (actor,)).fetchone()
    if row:
        start = int(row[0].split(":")[1])
        if minute < start + celebrating.LASTS and not went(db, actor, start):
            return start


def went(db, actor, start):
    return db.execute("SELECT 1 FROM observations WHERE observer=? AND event_id=?", (actor, f"attended:{start}:{actor}")).fetchone() is not None


def invited(db, speaker, listener, minute, place):
    """Being asked counts, whatever they answer. Nobody who was asked is left out."""
    from .perception import save
    start = expected(db, speaker, minute)
    if start is not None:
        for name, other in ((speaker, listener), (listener, speaker)):
            save(db, name, Observation(f"invited:{start}:{other}", minute, "self", "invited", speaker, listener, place, "festival"))


def company(db, event):
    """Those who spent at least an hour there at the same time, unless this NPC resents them."""
    begun = int(event.event_id.rsplit(":", 1)[1])
    found = []
    for name, key, end, done in db.execute("SELECT actor,event_id,minute,done FROM events WHERE kind=? AND actor!=? ORDER BY actor",
                                           (celebrating.KIND, event.actor)).fetchall():
        shared = min(event.minute, end if done else event.minute) - max(begun, int(key.rsplit(":", 1)[1]))
        bond, = db.execute("SELECT bond FROM relations WHERE source=? AND target=?", (event.actor, name)).fetchone()
        if shared >= 60 and (name == event.target or regard(json.loads(bond)) > -20):
            found.append(name)
    return found




def attended(db, event):
    """Remember the evening and grow closer to whoever was there."""
    from .perception import save
    start = (get(db, KEY) or dict(start=event.minute//1440*1440+celebrating.OPENS))["start"]
    others = company(db, event)
    fact = f"{event.actor} went to the festival in town" + (" with " + " and ".join(others) if others else " alone")
    save(db, event.actor, Observation(f"attended:{start}:{event.actor}", event.minute, "self", "attended", event.actor, None, celebrating.PLACE, fact))
    for other in others:
        for key, delta in celebrating.COMPANY.items():
            shift(db, event.actor, key, delta)
        db.execute("""UPDATE relations SET bond=json_set(bond,'$.friendship',json_extract(bond,'$.friendship')
                      +(100-json_extract(bond,'$.friendship'))*?/100) WHERE source=? AND target=?""", (celebrating.CLOSER, event.actor, other))


def shift(db, name, key, delta):
    db.execute("""UPDATE characters SET profile=json_set(profile,'$.'||?,
                  max(0,min(100,json_extract(profile,'$.'||?)+?))) WHERE name=?""", (key, key, delta, name))


def heard(db, listener, observation):
    """Hearing that others went together hurts someone they never asked."""
    from .perception import save
    start = int(observation.event_id.split(":")[1])
    if " with " not in observation.fact or listener in observation.fact or went(db, listener, start) or db.execute(
            "SELECT 1 FROM observations WHERE observer=? AND kind='invited' AND event_id GLOB ?", (listener, f"invited:{start}:*")).fetchone():
        return
    from .clock import Clock
    if save(db, listener, Observation(f"leftout:{start}", Clock(db).minute, "self", "leftout", listener, observation.subject, celebrating.PLACE,
                                      f"{observation.subject} went to the festival without asking {listener}")):
        for key, delta in celebrating.LEFT_OUT.items():
            shift(db, listener, key, delta)


def close(db, minute):
    """Those who had agreed to go together remember if one or both never came. Nobody is blamed for a storm."""
    from .knowledge import drop, open_promises
    from .perception import save
    start = (get(db, KEY) or {}).get("start")
    if start is None:
        return False
    came = {name for name, in db.execute("SELECT actor FROM events WHERE kind=? AND minute>?", (celebrating.KIND, start))}
    pairs = {tuple(sorted((name, other))) for name, in db.execute("SELECT name FROM characters").fetchall()
             for other, kind, _ in open_promises(db, name, minute) if kind == celebrating.KIND}
    for pair in sorted(pairs):
        for name, other in (pair, pair[::-1]):
            drop(db, name, other, celebrating.KIND)
        if weather.now(db).get("phase") == "storm" or set(pair) <= came:
            continue
        for absent, waiting in (pair, pair[::-1]):
            if waiting in came:
                fact = f"{absent} did not come to the festival with {waiting} as agreed"
                for name in pair:
                    save(db, name, Observation(f"stoodup:{start}:{absent}:{waiting}", minute, "self", "stoodup", absent, waiting, celebrating.PLACE, fact))
        if not set(pair) & came:
            for name, other in (pair, pair[::-1]):
                save(db, name, Observation(f"missed:{start}:{pair[0]}:{pair[1]}", minute, "self", "missed", name, other, celebrating.PLACE,
                                           f"{name} and {other} never went to the festival they had agreed on"))
    db.execute("DELETE FROM meta WHERE key=?", (KEY,))
    return True


def described(a, minute):
    start = a.get("festival")
    if start is None:
        return []
    ends = f"{(celebrating.OPENS+celebrating.LASTS)//60}:00"
    if minute >= start:
        return [f"The festival in town is on until {ends}. Anyone may go, alone or with others."]
    hours = (start - minute + 59) // 60
    return [f"A festival opens in town in {hours} hour{'s' * (hours != 1)} and lasts until {ends} that evening. Anyone may go, alone or with others."]
