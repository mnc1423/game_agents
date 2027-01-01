"""Apply saved activities within the caller's transaction."""
from dataclasses import replace
import json
from sqlite3 import Connection

from characters.layers import MEDIUM, normal
from actions import (attempting, boredom, celebrating, defending, dining, driven, eating, exploring, food, gathering, healer, helping, leisure, lost, market, medicine, money, potion, questing, resting, searching, shopping, sleeping, strain,
                     studying, training, visiting, watching, working)
from . import goals, healing, reviews, routine, shortage
from .clock import Clock, MOTIVATION_INTERVAL
from .events import Event, Observation
from .perception import nearby, perspective, save

ACTIVITIES = {"sleep": sleeping, "rest": resting, "study": studying, "train": training, "eat": eating, "gather": gathering,
              "work": working, "mine": working.Mine(), "dine": dining, market.FOOD: shopping.food, market.BANDAGES: shopping.bandages,
              market.MEDICINE: shopping.medicine, medicine.KIND: medicine, market.POTION: shopping.potion, potion.KIND: potion, searching.KIND: searching, watching.KIND: watching,
              defending.PREPARE: defending.prepare, celebrating.KIND: celebrating,
              exploring.KIND: exploring, attempting.KIND: attempting, healer.KIND: healer} | visiting.KINDS | leisure.KINDS | lost.KINDS | defending.RESPONSES
# These end with the walk back to camp.
ERRANDS = ("gather", *market.GOODS, searching.KIND, exploring.KIND, visiting.JOB, celebrating.KIND, healer.KIND, leisure.FISH, leisure.SWIM)
# Longer things an NPC can be in the middle of, ready to use after "kind IN" in a query.
SOLO = "(" + ",".join(f"'{kind}'" for kind in ACTIVITIES) + ")"
AWAKE = "(" + ",".join(f"'{kind}'" for kind in ACTIVITIES if kind != "sleep") + ")"
EFFECTS = {kind: module.EFFECTS for kind, module in ACTIVITIES.items()} | helping.EFFECTS | {questing.KIND: questing.EFFECTS}


def offered(view):
    """Someone lost in the forest, or caught in an attack, has their own few choices and none of the usual ones."""
    raid = view.attributes.get("raid")
    special = lost.KINDS if lost.is_lost(view) else defending.RESPONSES if raid else None
    # A potion is always at hand, as long as the attack leaves time to drink it.
    if special and (not raid or raid["ends"]-view.minute > potion.MINUTES):
        special = special | {potion.KIND: potion}
    return special or {kind: module for kind, module in ACTIVITIES.items() if kind not in lost.KINDS | defending.RESPONSES
                       and (kind != "mine" or view.attributes.get("mine", 0) > view.minute)}


def wait(db, view, length=MOTIVATION_INTERVAL):
    event = Event(f"idle:{view.actor}:{view.minute}", view.minute + length, "idle", view.actor, view.location)
    db.execute("UPDATE events SET minute=?,location=? WHERE event_id=? AND done=1",
               (event.minute, event.location, event.event_id))
    Clock(db).queue.schedule(event)
    # Re-enable a review canceled by a toggle in this same minute.
    db.execute("UPDATE events SET done=0 WHERE event_id=?", (event.event_id,))
    return event


def apply_once(db: Connection, event: Event) -> bool:
    row = db.execute("""
        SELECT event_id, minute, kind, actor, location, target, done FROM events WHERE event_id=?
    """, (event.event_id,)).fetchone()
    if not row or Event(*row[:6]) != event or (event.kind != "idle" and event.kind not in EFFECTS):
        raise ValueError("invalid activity event")
    if event.minute > Clock(db).minute:
        raise ValueError("activity is not due")
    if row[6]:
        return False

    if event.kind == "idle":
        db.execute("UPDATE events SET done=1 WHERE event_id=?", (event.event_id,))
        return True

    done = {"sleep": "woke up", "eat": "ate at camp", "gather": "gathered food in the forest",
            "work": "worked at the inn", "mine": "worked in the old mine", "dine": f"bought a meal at the inn for {money.count(money.PRICE)}",
            market.FOOD: "went to the market for food", market.BANDAGES: "went to the market for bandages",
            market.MEDICINE: "went to the market for medicine", medicine.KIND: "took a dose of medicine",
            market.POTION: "went to the market for a healing potion", potion.KIND: "drank a healing potion",
            visiting.MEET: "listened to the traveler", visiting.TRINKET: f"bought a trinket for {money.count(visiting.PRICE)}",
            visiting.JOB: "worked on the bridge", healer.KIND: "went to the healer in town", questing.KIND: "came back from the quest", celebrating.KIND: "went to the festival", defending.PREPARE: "prepared the camp's defenses", watching.KIND: "kept watch at camp", searching.KIND: f"searched the {event.location}", exploring.KIND: f"explored the {event.location}", leisure.FISH: "went fishing at the river", leisure.SWIM: "swam at the waterfall", leisure.DICE: "played dice at the inn", leisure.MUSIC: "made music at camp", attempting.KIND: "took the last step of a goal", lost.SHELTER: "sheltered in the forest",
            lost.CALL: "called out in the forest", lost.HOME: "tried to find the way home", lost.FORAGE: "found berries and roots in the forest"}.get(event.kind, event.kind)
    done = helping.DONE.get(event.kind, done)
    finish(db, event, event.minute, done.format(event.target))
    return True


def current(db, actor):
    """The activity this NPC is in the middle of, if any."""
    row = db.execute(f"""
        SELECT event_id,minute,kind,actor,location,target FROM events
        WHERE actor=? AND done=0 AND kind IN {SOLO}
    """, (actor,)).fetchone()
    return Event(*row) if row else None


def prospect(db, actor):
    """The NPC's view as it would be if they stopped their activity now."""
    view, event = perspective(db, actor), current(db, actor)
    if not event:
        return view
    attributes = dict(view.attributes)
    wear(attributes, event, view.minute, routine.bored(db, actor, began(event)))
    return replace(view, attributes=attributes)


def feasible(db, actor, *, joint=False):
    """Every activity this NPC could start now, as (kind, place)."""
    view = prospect(db, actor)
    return [(a.kind, a.place) for module in offered(view).values() for a in module.propose(view)
            if (joint or a.kind not in visiting.JOINT) and (not joint or a.kind not in ("sleep", medicine.KIND, potion.KIND, healer.KIND, visiting.TRINKET, exploring.KIND, attempting.KIND) and (a.kind != "eat" or (view.attributes["food"] or 0) >= food.PAIR))]


def finish(db, event, end, description, *, helping_person=None):
    saved = db.execute("SELECT profile FROM characters WHERE name=?", (event.actor,)).fetchone()
    if not saved:
        raise ValueError("unknown actor")
    profile = json.loads(saved[0])
    before, stock = profile.copy(), food.stock(db)
    changes = wear(profile, event, end, routine.bored(db, event.actor, began(event)))
    elapsed = end - began(event)
    if event.kind == "gather":
        changes.append(f"camp food +{food.deposit(db, elapsed)}")
        if end >= event.minute:
            shortage.learn(db, event.actor, end, "scarce", event.location)
    if event.kind == leisure.FISH and end >= event.minute:
        changes.append(f"camp food +{food.store(db, leisure.CATCH)}")
    if event.kind in ("work", "mine"):
        from . import references
        wage = (references.wage(db, event, end, money.earned(elapsed), before, helping_person) if event.kind == "work"
                else working.SHIFT * elapsed // money.WORK_MINUTES)
        profile["coins"] += wage
        changes.append(f"coins +{wage}")
    if event.kind in market.GOODS and end >= event.minute:
        changes += shop(db, profile, event, end)
    day, minute = divmod(end, 1440)
    note = f"Day {day+1} {minute//60:02d}:{minute%60:02d} · {event.actor} {description}"
    if changes:
        note += " · " + ", ".join(changes)
    db.execute("UPDATE characters SET profile=? WHERE name=?", (json.dumps(profile), event.actor))
    if event.kind in (healer.KIND, "brought", "fetched") and end >= event.minute:
        found = healing.visit(db, event.actor, end, event.target, event.kind == "fetched")
        note += (" · " if not changes else ", ") + ", ".join(found)
        profile = healing.profile(db, event.actor)
    db.execute("INSERT INTO journal(actor,target,note) VALUES (?,NULL,?)", (event.actor, note))
    db.execute("UPDATE events SET done=1, minute=? WHERE event_id=?", (end, event.event_id))
    goals.worked(db, event, end, food.stock(db)-stock)
    reviews.changed(db, event.actor, before, profile)


def shop(db, profile, event, end):
    """Everyone at the market sees when something runs out."""
    kind = event.kind
    cost = market.price(db, kind)
    shortage.learn(db, event.actor, end, "dear", event.location)
    amount, left = market.purchase(db, profile, kind, end)
    if not left:
        for name in nearby(db, event.location):
            save(db, name, Observation(market.sold_out(kind, end), end, "seen", "soldout", "", "", event.location,
                                       f"the market had sold out of {market.GOODS[kind]}"))
    if not amount:
        return ["bought nothing"]
    if kind == market.FOOD:
        return [f"camp food +{amount}", f"coins -{amount*cost}"]
    return [f"{market.GOODS[kind]} +{amount}", f"coins -{amount*cost}"]


def began(event):
    return int(event.event_id.rsplit(":", 1)[1])


def wear(profile, event, end, bored):
    """Apply an activity's effects, in proportion when it ends early. bored: what they were bored of when they began."""
    started = began(event)
    changes = []
    effects = EFFECTS[event.kind]
    if event.kind == "rest" and event.minute-started > sleeping.BREAK_MINUTES:
        effects = resting.LEGACY_EFFECTS
    # Those who are badly hurt pay for hard work with their health.
    extra = strain.effects(profile, event.kind, event.location)
    for more in (extra, driven.eases(profile, event.kind), boredom.effects({"bored": bored}, event.kind)):
        effects = effects | {key: effects.get(key, 0) + delta for key, delta in more.items()}
    for key, delta in effects.items():
        old = profile[key]
        if delta > 0 and key in MEDIUM:
            baseline = normal(profile, key)
            if old >= baseline:
                delta = round(delta * (100-old) / (100-baseline)) if baseline < 100 else 0
        if end < event.minute:
            delta = round(delta * (end-started) / (event.minute-started))
        profile[key] = max(0, min(100, old + delta))
        if profile[key] != old:
            if key == "hunger" and profile[key] < old:
                profile.pop("hungry_hours", None)
            changes.append(f"{key} {profile[key]-old:+d}")
    return changes
