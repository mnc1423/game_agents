"""A report that someone is back, and what the listener makes of it."""
from actions import lost, searching, sickness
from motivation.utility import regard, search
from . import absence, helping, visitors
from .consequences import current, finish, wait
from .events import Event, Observation
from .happenings import journal, people, roll
from .memory import ago, retold
from .perception import asleep, move, nearby, perspective, save

PASSER = "A passer-by"


def decision(db, view, name, teller, saw, key, mind):
    actor, minute = view.actor, view.minute
    last = view.attributes["absent"][name]
    source = "saw" if saw else "only heard about"
    last_seen = retold(actor, last["fact"], "You")
    question = (f"{teller} tells you that {name} is back at camp. {teller} says they {source} the return. "
                f"{last_seen} {ago(minute-last['minute'])}.")
    options = dict(stop=f"Call off your search for {name}.", on=f"Keep looking for {name}.")
    busy = current(db, actor)
    free = not busy or busy.kind == searching.KIND
    if free and view.location != "camp" and not sickness.weak(view):
        options["see"] = f"Go to camp and look for {name} there."
    ask = getattr(mind, "recall", None)
    pick = ask(db, actor, question, options) if ask else None
    if valid(pick, options):
        return pick["choice"], pick["say"].strip()

    return fallback(db, view, name, teller, saw, key, options)


def valid(pick, options):
    fields = ("choice", "thought", "say")
    return (isinstance(pick, dict) and all(isinstance(pick.get(k), str) and pick[k].strip() for k in fields)
            and pick["choice"] in options and len(pick["say"]) <= 160 and len(pick["thought"]) <= 220)


def fallback(db, view, name, teller, saw, key, options):
    worry = search(view.attributes)
    care = worry["worry"] + worry["personality"] + regard(view.relationships[name])/4
    trust = regard(view.relationships[teller])/3 if teller in view.relationships else 0
    scores = dict(stop=45+30*saw+trust, on=care+worry["tired"], see=care*.6+30+worry["tired"]/2)
    choice = max(options, key=lambda k: scores[k]+roll(db, "recall", view.actor, key, k)%41)
    return choice, dict(stop="I'll stop looking.", on="I'll keep looking.", see="I'll go and see.")[choice]


def hear(db, actor, name, teller, saw, key, mind=None):
    from .activities import autonomous
    view = perspective(db, actor)
    minute = view.minute
    if actor in helping.occupied(db) or view.location == lost.PLACE:
        return
    if name not in view.attributes.get("absent", {}):
        return
    if name in nearby(db, view.location):
        absence.saw(db, actor, [name], minute, view.location)
        return
    if db.execute("SELECT 1 FROM observations WHERE observer=? AND event_id=? AND kind='report'", (actor, key)).fetchone():
        return
    choice, line = decision(db, view, name, teller, saw, key, mind)
    claim = f"saw {name} at camp" if saw else f"heard that {name} was back at camp"
    fact = f"{teller} told {actor} they {claim}"
    save(db, actor, Observation(key, minute, "self", "report", actor, name, view.location, fact))
    journal(db, minute, f'{fact}. {actor} said, “{line}”')
    if choice == "on":
        journal(db, minute, f"{actor} kept looking for {name}.")
        return
    busy = current(db, actor)
    searching_now = busy and busy.kind == searching.KIND
    if searching_now:
        finish(db, busy, minute, "stopped searching after news from "+teller)
    if choice == "stop":
        stop(db, view, name, teller, key)
    else:
        check(db, view, name, teller, key)
    if searching_now and autonomous(db):
        wait(db, perspective(db, actor))


def stop(db, view, name, teller, key):
    actor, minute = view.actor, view.minute
    source = teller.lower() if teller == PASSER else teller
    fact = f"{actor} called off the search for {name} on word from {source}"
    # Start counting waking hours again without inventing a sighting.
    seen = absence.sightings(db, actor)
    if name in seen:
        seen[name][2] = 0
        absence.keep(db, actor, seen)
    save(db, actor, Observation(key, minute, "self", "stopped", actor, name, view.location, fact))
    if absence.missing(db).get("name") == name:
        visitors.put(db, f"called:{actor}:{name}", dict(key=key, fact=fact))
    journal(db, minute, fact+".")


def check(db, view, name, teller, key):
    actor, minute = view.actor, view.minute
    move(db, view, Event(f"check:{actor}:{key}", minute, "walk", actor, "camp"))
    db.execute("UPDATE events SET location='camp' WHERE actor=? AND kind='idle' AND done=0", (actor,))
    if name in nearby(db, "camp"):
        journal(db, minute, f"{actor} found {name} at camp.")
    else:
        fact = f"{actor} checked what {teller} said and found {name} was not at camp"
        save(db, actor, Observation(key, minute, "self", "checked", actor, name, "camp", fact))
        journal(db, minute, fact+".")


def meet(db, actor, name, minute, place):
    """The one who stopped can tell the friend about it once they meet again."""
    key = f"called:{actor}:{name}"
    news = visitors.get(db, key)
    if not news or asleep(db, name) or asleep(db, actor):
        return
    fact = f"{actor} told {name} that {news['fact']} while {name} was still lost"
    for who in (actor, name):
        save(db, who, Observation("met:"+news["key"], minute, "self", "learned", actor, name, place, fact))
    journal(db, minute, fact+".")
    db.execute("DELETE FROM meta WHERE key=?", (key,))


def report(db, minute, mind=None, manual=False):
    name = absence.missing(db).get("name")
    if not name:
        if manual:
            raise ValueError("Nobody is missing.")
        return
    key = f"passer:{name}:{minute}"
    busy = helping.occupied(db)
    ready = [n for n in people(db) if n != name and n not in busy and name in absence.absent(db, n, minute)]
    if not ready:
        if manual:
            raise ValueError("Nobody is looking for them yet.")
        return
    actor = ready[roll(db, key, "who") % len(ready)]
    hear(db, actor, name, PASSER, roll(db, key, "saw") % 2 == 0, key, mind)
