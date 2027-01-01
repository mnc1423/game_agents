"""What a visit to or from the healer does, who pays for it, and what those who were there remember."""
import json

from actions import healer, money, weather
from .events import Observation
from .perception import save


def profile(db, name):
    return json.loads(db.execute("SELECT profile FROM characters WHERE name=?", (name,)).fetchone()[0])


def treated(db, name, minute):
    """Whether the healer saw them within the last day."""
    return db.execute("SELECT 1 FROM observations WHERE observer=? AND subject=? AND kind='healed' AND source='self' AND minute>?",
                      (name, name, minute-healer.AGAIN)).fetchone() is not None


def closed(db, patient, minute):
    """Why the healer cannot treat them now, whoever helps, or None."""
    if why := healer.closed(minute, weather.now(db).get("phase") == "storm"):
        return why
    if treated(db, patient, minute):
        return "the healer already treated them within the last day"


def obstacle(db, patient, helper, minute):
    """Why this helper cannot bring the two together now, or None."""
    if why := closed(db, patient, minute):
        return why
    if max(profile(db, name)["coins"] for name in (patient, helper)) < healer.PRICE:
        return f"the healer costs {money.count(healer.PRICE)}, which neither of you has"


def visit(db, patient, minute, helper=None, fetched=False):
    """Treat and charge someone. Return what changed, in words."""
    from . import favors, happenings
    me = profile(db, patient)
    payer = patient if me["coins"] >= healer.PRICE or not helper else helper
    purse = profile(db, payer)["coins"]
    if purse < healer.PRICE:
        return ["nobody could pay the healer"]
    result = healer.outcome(happenings.roll(db, "healer", patient, minute))
    if result == "dear" and purse < healer.PRICE+healer.EXTRA:
        result = "well"
    cost = healer.PRICE + healer.EXTRA*(result == "dear")
    changes = []
    for key, delta in healer.RESULTS[result][1].items():
        lowest = min(me[key], healer.LOWEST) if key == "health" else 0
        new = max(lowest, min(100, me[key]+delta))
        if new != me[key]:
            changes.append(f"{key} {new-me[key]:+d}")
        db.execute("UPDATE characters SET profile=json_set(profile,'$.'||?,?) WHERE name=?", (key, new, patient))
    favors.shift(db, payer, "coins", -cost)
    changes.append(f"{'coins' if payer == patient else payer+' paid'} {cost if payer != patient else -cost}")
    if me["illness"] and not max(0, me["illness"]+healer.RESULTS[result][1]["illness"]):
        happenings.recover(db, patient, minute)
    if payer != patient:
        favors.owe(db, patient, payer, cost, minute, "the healer")
    fact = f"{patient} {'had the healer come' if fetched else 'went to the healer in town'} {healer.FACTS[result]}"
    place = "camp" if fetched else healer.PLACE
    for name in (patient, helper) if helper else (patient,):
        save(db, name, Observation(f"healed:{patient}:{minute}", minute, "self" if name == patient else "seen", "healed", patient, None, place, fact))
    return changes
