"""Who can be helped here, and what help leaves behind."""
import json

from actions import food, market, money, questing, sickness
from actions.helping import AIDS, EFFECTS, HEALER, signs, wanted
from . import healing
from .clock import Clock
from .events import Event
from .perception import SIGHTING_MINUTES, asleep, nearby, record

# The same help does nothing more for someone until this has passed.
HELP_AGAIN = 240
REFUSED = 360


def profile(db, name):
    return json.loads(db.execute("SELECT profile FROM characters WHERE name=?", (name,)).fetchone()[0])


def occupied(db):
    """Those asleep, out on a quest, or in the middle of giving or getting help."""
    return {n for n, kind in db.execute("SELECT actor,kind FROM events WHERE done=0") if kind in ("sleep", questing.KIND) or kind in EFFECTS}


def recent_aid(db, actor, minute):
    return {k for k, in db.execute("SELECT kind FROM events WHERE actor=? AND minute>?", (actor, minute-HELP_AGAIN))}


def refusals(db, actor, minute, kind, asked=None):
    """Who turned them down lately. With asked only a no to that request counts, or not wanting to talk at all."""
    rows = db.execute("""SELECT other,kind,event_id FROM observations WHERE observer=? AND subject=? AND source='self'
                         AND kind IN ('refused',?) AND minute>? AND minute<=?""", (actor, actor, kind, minute-REFUSED, minute))
    # The ID of a turned down request ends with what was asked. Older saves leave that out, and then it counts for everything.
    return {n for n, seen, key in rows if asked is None or seen == "refused" or key.endswith((":ask", ":ask:"+asked))}


def able_to_help(db, name):
    # A physical requirement checked by the simulation for both offers and requests.
    me = profile(db, name)
    return me["health"] >= 30 and me["illness"] < sickness.WEAK


def cooking_obstacle(db, me):
    if me["location"] != "camp":
        return "cooking requires a campfire at camp"
    if food.stock(db) < food.MEAL:
        return "there is no food at camp"


def needs(db, actor):
    """Each visible need of the people here, as (name, aid, why it cannot be helped now or None)."""
    me, minute, busy = profile(db, actor), Clock(db).minute, occupied(db)
    refused = refusals(db, actor, minute, "unaided")
    able = able_to_help(db, actor)
    for name in nearby(db, me["location"]):
        if name == actor:
            continue
        had = recent_aid(db, name, minute)
        eating = db.execute("SELECT 1 FROM events WHERE actor=? AND kind IN ('eat','dine') AND done=0", (name,)).fetchone()
        for aid in wanted(profile(db, name), me["location"]):
            yield name, aid, ("they are asleep, which already helps them recover" if asleep(db, name) else
                              "they are already eating" if eating and aid in ("feed", "buy") else
                              "someone is helping or being helped" if name in busy or actor in busy else
                              "they had this help in the last few hours" if AIDS[aid] in had else
                              "they turned you down a while ago" if name in refused else
                              "you are too badly hurt or sick yourself" if not able else
                              healing.obstacle(db, name, actor, minute) if aid in HEALER else
                              cooking_obstacle(db, me) if aid == "feed" else
                              f"a meal here costs {money.count(money.PRICE)} and you have {me['coins']}"
                              if aid == "buy" and me["coins"] < money.PRICE else None)


def remembered(db, view):
    """Last visible signs, independent of anything that happened out of sight."""
    return {name: json.loads(fact) for name, fact in db.execute("""
        SELECT subject,fact FROM observations WHERE observer=? AND source='seen' AND kind='signs'
        AND minute BETWEEN ? AND ? ORDER BY id
    """, (view.actor, view.minute-SIGHTING_MINUTES, view.minute))}


def seekable(db, view, places):
    """Use only the seeker's own sightings, supplies, refusals and past help."""
    signs_seen = remembered(db, view)
    if not signs_seen or not able_to_help(db, view.actor) or view.actor in occupied(db):
        return
    refused = refusals(db, view.actor, view.minute, "unaided")
    helped = set(db.execute("""SELECT target,kind FROM events WHERE actor=? AND done=1
                               AND kind IN ('feed','tend','buy','nurse','comfort') AND minute>?""",
                            (view.actor, view.minute-HELP_AGAIN)))
    for other, seen in signs_seen.items():
        place = places.get(other)
        if not place or place == view.location or other in refused:
            continue
        for aid in seen:
            if aid == "feed" and place == money.PLACE and "hungry" in seen[aid] and view.attributes["coins"] >= money.PRICE:
                aid = "buy"
            elif aid == "feed" and (place != "camp" or not view.attributes["food"]):
                continue
            if (other, aid) not in helped:
                yield other, aid, place


def known(db, view, aid):
    """How many others this NPC knows to need this kind of help, from seeing them now or in the last hours."""
    here = {n: signs(profile(db, n)) for n in nearby(db, view.location) if n != view.actor}
    return sum(aid in seen for seen in (remembered(db, view) | here).values())


# What each kind of help uses up when the helper has it, and what that adds.
SUPPLIES = {"tend": ("bandages", "a roll of bandages", market.DRESSING),
            "nurse": ("medicine", "a dose of medicine", {"illness": -sickness.MEDICINE})}


def supply(db, helper, other, aid):
    item, what, gains = SUPPLIES[aid]
    if not db.execute("""UPDATE characters SET profile=json_set(profile,'$.'||?,json_extract(profile,'$.'||?)-1)
                         WHERE name=? AND json_extract(profile,'$.'||?)>0""", (item, item, helper, item)).rowcount:
        return
    for key, delta in gains.items():
        db.execute("""UPDATE characters SET profile=json_set(profile,'$.'||?,
                      max(0,min(100,json_extract(profile,'$.'||?)+?))) WHERE name=?""", (key, key, delta, other))
    db.execute("INSERT INTO journal(actor,target,note) VALUES (?,?,?)",
               (helper, other, f"{helper} used {what} on {other} · "
                               + ", ".join(f"{key} {delta:+d}" for key, delta in gains.items())))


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
    aids = wanted(me, me["location"])
    if not aids:
        return {}
    busy = occupied(db)
    if actor in busy:
        return {}
    minute = Clock(db).minute
    had = recent_aid(db, actor, minute)
    available = [aid for aid in aids if AIDS[aid] not in had
                 and (aid != "feed" or not cooking_obstacle(db, me))
                 and (aid != "buy" or me["coins"] < money.PRICE)
                 and (aid not in HEALER or not healing.closed(db, actor, minute))]
    rejected = refusals(db, actor, minute, "denied", "help")
    return {name: available for name in nearby(db, me["location"])
            if available and name != actor and name not in busy and name not in rejected
            and able_to_help(db, name)}


def complete(db, event):
    """Both remember the help. Each step up is smaller than the last."""
    helper, other = event.actor, event.target
    if event.kind in SUPPLIES:
        supply(db, helper, other, event.kind)
    record(db, Event(event.event_id+":done", event.minute, dict(bring="escorted", fetch="called").get(event.kind, "aided"), other, profile(db, other)["location"], helper))
    for source, target, gains in ((other, helper, dict(trust=5, friendship=5)), (helper, other, dict(friendship=2))):
        for key, most in gains.items():
            old, = db.execute("SELECT json_extract(bond,'$.'||?) FROM relations WHERE source=? AND target=?",
                              (key, source, target)).fetchone()
            db.execute("UPDATE relations SET bond=json_set(bond,'$.'||?,?) WHERE source=? AND target=?",
                       (key, old + round(most*(100-old)/100), source, target))
