"""A traveler or a notice at the inn. Only those who go there find out, and everyone else has to be told."""
import json

from actions import visiting
from .events import Event, Observation


def get(db, key):
    row = db.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
    return json.loads(row[0]) if row else {}


def put(db, key, value):
    db.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", (key, json.dumps(value)))


def working(db):
    """Two people are on the job right now."""
    return db.execute("SELECT 1 FROM events WHERE kind=? AND done=0", (visiting.JOB,)).fetchone() is not None


def notice(db, name, minute):
    """What anyone awake at the inn sees: a guest, a notice, or that either is gone."""
    from . import quests, reviews
    from .perception import asleep, save
    quests.notice(db, name, minute)
    place, = db.execute("SELECT json_extract(profile,'$.location') FROM characters WHERE name=?", (name,)).fetchone()
    if place != visiting.INN or asleep(db, name):
        return
    guest, job = get(db, "traveler"), get(db, "job")
    if guest.get("family"):
        save(db, name, Observation(f"thanks:{guest['id']}", minute, "seen", "thanks", "", "", visiting.INN,
                                   "a traveler brought food and bandages from the child's family to thank the party"))
    if guest and save(db, name, Observation(f"traveler:{guest['id']}", minute, "seen", "traveler", "", "", visiting.INN,
                                            "a traveler was staying at the inn, with stories and a trinket for sale")):
        reviews.schedule(db, name, "traveler", name, "You noticed a traveler at the inn.")
    if guest.get("sold"):
        save(db, name, Observation(f"sold:{guest['id']}", minute, "seen", "sold", "", "", visiting.INN, "the traveler had sold the trinket"))
    if job and not working(db) and save(db, name, Observation(
            f"job:{job['id']}", minute, "seen", "job", "", "", visiting.INN,
            f"a notice at the inn offered {visiting.PAY} coins to two people for repairing the bridge at the river")):
        reviews.schedule(db, name, "job", name, "You noticed an offer of work on the wall of the inn.")
    believed = offer(db, name, minute)
    if believed and (not job or working(db) or believed != f"job:{job['id']}"):
        gone(db, name, believed, minute, visiting.INN)


def gone(db, name, key, minute, place):
    from .perception import save
    save(db, name, Observation(key.replace("job:", "jobgone:"), minute, "seen", "jobgone", "", "", place, "the bridge job was already taken or over"))


def offer(db, actor, minute):
    """The job this NPC believes is still open."""
    row = db.execute("""SELECT event_id FROM observations WHERE observer=? AND kind='job' AND minute>? ORDER BY minute DESC,id DESC LIMIT 1""",
                     (actor, minute-visiting.OPEN)).fetchone()
    if row and int(row[0].split(":")[1]) + visiting.OPEN > minute and not db.execute(
            "SELECT 1 FROM observations WHERE observer=? AND event_id=?", (actor, row[0].replace("job:", "jobgone:"))).fetchone():
        return row[0]


def senses(db, actor, minute):
    """What this NPC believes about the traveler and the job."""
    found = {}
    row = db.execute("SELECT event_id FROM observations WHERE observer=? AND kind='traveler' ORDER BY minute DESC,id DESC LIMIT 1", (actor,)).fetchone()
    if row and int(row[0].split(":")[1]) + visiting.STAYS > minute:
        number = row[0].split(":")[1]
        known = {(kind, source == "self") for kind, source in db.execute(
            "SELECT kind,source FROM observations WHERE observer=? AND event_id IN (?,?)", (actor, "tale:"+number, "sold:"+number))}
        # Hearing the story from someone else is not the same as meeting the traveler.
        found["traveler"] = dict.fromkeys(["met"] * (("tale", True) in known), True) | dict.fromkeys(["sold"] * any(k == "sold" for k, _ in known), True)
    if offer(db, actor, minute):
        found["job"] = True
    return found


def met(db, event):
    """The traveler tells everyone the same story, worth passing on."""
    from .perception import save
    guest = get(db, "traveler")
    if guest and not save(db, event.actor, Observation(f"tale:{guest['id']}", event.minute, "self", "tale", "", "", visiting.INN,
                                                       "a traveler said that " + visiting.TALES[guest["tale"]])):
        # They had the story from someone else, and now from the traveler.
        db.execute("UPDATE observations SET source='self',minute=? WHERE observer=? AND event_id=?", (event.minute, event.actor, f"tale:{guest['id']}"))


def sell(db, actor):
    """Pay for the one trinket. False if someone else was faster."""
    guest = get(db, "traveler")
    if not guest or guest.get("sold"):
        return False
    put(db, "traveler", guest | {"sold": True})
    db.execute("""UPDATE characters SET profile=json_set(profile,'$.coins',json_extract(profile,'$.coins')-?,
                  '$.trinkets',coalesce(json_extract(profile,'$.trinkets'),0)+1) WHERE name=?""", (visiting.PRICE, actor))
    return True


def give(db, view, other):
    from .perception import record
    db.execute("UPDATE characters SET profile=json_set(profile,'$.trinkets',json_extract(profile,'$.trinkets')-1) WHERE name=?", (view.actor,))
    db.execute("""UPDATE characters SET profile=json_set(profile,'$.gratitude',min(100,json_extract(profile,'$.gratitude')+15),
                  '$.mood',min(100,json_extract(profile,'$.mood')+8)) WHERE name=?""", (other,))
    record(db, Event(f"gift:{view.actor}:{other}:{view.minute}", view.minute, "gift", other, view.location, view.actor))
    for source, target, most in ((other, view.actor, 12), (view.actor, other, 4)):
        db.execute("""UPDATE relations SET bond=json_set(bond,'$.friendship',json_extract(bond,'$.friendship')
                      +(100-json_extract(bond,'$.friendship'))*?/100) WHERE source=? AND target=?""", (most, source, target))


def claim(db, first, second, minute):
    """Two people arrive at the bridge. False if the job is gone, which both then know."""
    job = get(db, "job")
    if job and not working(db):
        return True
    for name in (first, second):
        if key := offer(db, name, minute):
            gone(db, name, key, minute, visiting.SITE)
    return False


def worked(db, event):
    """Pay for work that both saw through. Whoever is left alone remembers who left."""
    from .perception import save
    partner = event.target
    row = db.execute("SELECT minute,done FROM events WHERE actor=? AND target=? AND kind=? ORDER BY seq DESC LIMIT 1",
                     (partner, event.actor, visiting.JOB)).fetchone()
    stamp = f"Day {event.minute//1440+1} {event.minute//60%24:02d}:{event.minute%60:02d}"
    if row and row[0] == event.minute:
        db.execute("UPDATE characters SET profile=json_set(profile,'$.coins',json_extract(profile,'$.coins')+?) WHERE name=?", (visiting.SHARE, event.actor))
        db.execute("INSERT INTO journal(actor,target,note) VALUES (?,?,?)", (event.actor, partner,
                   f"{stamp} · {event.actor} was paid {visiting.SHARE} coins for repairing the bridge"))
        if row[1]:
            db.execute("DELETE FROM meta WHERE key='job'")
        if key := offer(db, event.actor, event.minute):
            gone(db, event.actor, key, event.minute, visiting.SITE)
        return
    save(db, event.actor, Observation(event.event_id+":quit", event.minute, "self", "quit", partner, event.actor, visiting.SITE,
                                      f"{partner} left the bridge job early and cost {event.actor} the pay"))


def expire(db, minute):
    """The offer ends. Those who said they would do it together and never did both remember that."""
    from .knowledge import open_promises
    from .perception import save
    if not get(db, "job"):
        return False
    db.execute("DELETE FROM meta WHERE key='job'")
    for name, in db.execute("SELECT name FROM characters ORDER BY rowid").fetchall():
        for other, kind, made in open_promises(db, name, minute):
            if kind == visiting.JOB:
                save(db, name, Observation(f"letdown:{made}:{min(name, other)}:{max(name, other)}", minute, "self", "letdown", name, other, visiting.INN,
                                           f"{name} and {other} never did the bridge job they had agreed on"))
    return True


def described(db, actor, a, minute):
    notes = []
    if (guest := a.get("traveler")) is not None:
        row = db.execute("SELECT event_id FROM observations WHERE observer=? AND kind='traveler' ORDER BY minute DESC,id DESC LIMIT 1", (actor,)).fetchone()
        hours = (int(row[0].split(":")[1]) + visiting.STAYS - minute + 59) // 60
        notes.append(f"A traveler is staying at the inn for {hours} more hour{'s' * (hours != 1)}." + (" You have heard their story." if guest.get("met") else " They tell stories.")
                     + (" Their trinket has been sold." if guest.get("sold") else f" They sell one trinket for {visiting.PRICE} coins, which makes a fine gift."))
    if a.get("job"):
        until = (int(offer(db, actor, minute).split(":")[1]) + visiting.OPEN - minute + 59) // 60
        notes.append(f"Work is on offer for {until} more hour{'s' * (until != 1)}: repairing the bridge at the river takes two people 4 hours and pays {visiting.SHARE} coins each. "
                     "You need someone to agree to do it with you, and both must stay to the end to be paid.")
    if count := a.get("trinkets"):
        notes.append(f"You carry {'a trinket' if count == 1 else f'{count} trinkets'} you could give to someone.")
    return notes
