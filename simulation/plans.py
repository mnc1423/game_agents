"""What someone means to do later today. Only they know, until they tell someone, and they may still change their mind."""
import json

from actions import leisure, lost, market, sleeping
from .events import Observation, at, phrase
from .memory import ago

# When each part of the day begins and ends, in hours.
PARTS = {"afternoon": (sleeping.NOON, sleeping.EVENING), "evening": (sleeping.EVENING, sleeping.NIGHT)}
KINDS = ("study", "train", "gather", "work", market.FOOD, *leisure.KINDS)
# They think about it once a day, on the first occasion before this hour.
UNTIL = 15
NONE = "none"


def get(db, actor):
    row = db.execute("SELECT value FROM meta WHERE key=?", ("plan:"+actor,)).fetchone()
    return json.loads(row[0]) if row else {}


def put(db, actor, value):
    db.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", ("plan:"+actor, json.dumps(value)))


def candidates(db, view):
    """What they could plan now, as activity@place:part. Being tired this morning rules out nothing for tonight."""
    hour, day = sleeping.hour(view.minute), view.minute//1440
    if not sleeping.DAWN <= hour < UNTIL or get(db, view.actor).get("day") == day or view.attributes.get("raid") or lost.is_lost(view):
        return []
    from .consequences import ACTIVITIES
    from dataclasses import replace
    rested = replace(view, attributes=view.attributes | dict(fatigue=0, energy=100, sleepiness=0, pain=0))
    return [f"{action.kind}@{action.place}:{part}" for part, (begins, _) in PARTS.items() if hour < begins
            for kind in KINDS for action in ACTIVITIES[kind].propose(rested)]


def words(choice):
    kind, _, rest = choice.partition("@")
    place, part = rest.split(":")
    return f"{phrase(kind)} {at(place)} this {part}"


def make(db, view, choice, why):
    day = view.minute//1440
    if choice == NONE:
        return put(db, view.actor, dict(day=day))
    kind, _, rest = choice.partition("@")
    place, part = rest.split(":")
    begins, ends = (day*1440 + hour*60 for hour in PARTS[part])
    text = words(choice)
    put(db, view.actor, dict(day=day, kind=kind, place=place, text=text, begins=begins, ends=ends, made=view.minute, done=None))
    from .perception import save
    save(db, view.actor, Observation(f"plan:{view.actor}:{begins}:{ends}:{kind}", view.minute, "self", "plan", view.actor, None, place, f"{view.actor} will {text}"))
    db.execute("INSERT INTO journal(actor,target,note) VALUES (?,NULL,?)",
               (view.actor, f"Day {day+1} {view.minute//60%24:02d}:{view.minute%60:02d} · {view.actor} planned to {text} · {why}"))


def current(db, actor, minute):
    """Their own plan, while there is still time for it."""
    plan = get(db, actor)
    return plan if plan.get("kind") and plan["done"] is None and minute < plan["ends"] else None


def started(db, actor, kind, minute):
    plan = current(db, actor, minute)
    if plan and plan["kind"] == kind and minute >= plan["begins"]:
        put(db, actor, plan | dict(done=minute))


def believed(db, actor, minute):
    """What they were told of others' plans and have no reason to doubt, by person."""
    found = {}
    for key, subject, place, fact, source in db.execute("""
            SELECT event_id,subject,place,fact,source FROM observations WHERE observer=? AND kind='plan' AND subject!=?
            AND minute BETWEEN ?-1440 AND ? ORDER BY minute DESC,id DESC""", (actor, actor, minute, minute)):
        begins, ends = (int(n) for n in key.split(":")[2:4])
        if subject in found or minute >= ends:
            continue
        # Seeing them somewhere else at that time says more than what they had planned.
        if db.execute("SELECT 1 FROM observations WHERE observer=? AND subject=? AND kind='whereabouts' AND minute>=? AND place!=?",
                      (actor, subject, begins, place)).fetchone():
            continue
        found[subject] = dict(place=place, begins=begins, ends=ends, fact=fact, source=source.removeprefix("told:"), part=fact.rsplit(" ", 1)[1])
    return found


def news(db, actor, minute):
    """The observations about plans that are still worth passing on."""
    others, mine = believed(db, actor, minute), current(db, actor, minute)
    facts = {subject: plan["fact"] for subject, plan in others.items()}
    if mine:
        facts[actor] = f"{actor} will {mine['text']}"
    return {(subject, fact) for subject, fact in facts.items()}


def described(db, actor, minute):
    plan = current(db, actor, minute)
    if not plan:
        return []
    told = [name for name, in db.execute("""SELECT DISTINCT t.other FROM observations t JOIN observations p ON p.observer=t.observer AND CAST(p.id AS TEXT)=t.fact
                                            WHERE t.observer=? AND t.kind='told' AND p.kind='plan' AND p.subject=? AND p.minute=? ORDER BY t.id""", (actor, actor, plan["made"]))]
    return [f"You planned {ago(minute-plan['made'])} to {plan['text']}{', which is now' if minute >= plan['begins'] else ''}."
            + (f" You told {' and '.join(told)}." if told else " Nobody else knows.")]


def heard(db, actor, minute):
    """Others' plans in words, with who said so."""
    lines = []
    for name, plan in believed(db, actor, minute).items():
        what = plan["fact"][len(name):]
        lines.append(f"{name} told you that they{what}." if plan["source"] == name else f"{plan['source']} told you that {name}{what}.")
    return lines
