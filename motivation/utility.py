"""Explain how feasible activities compare for one character."""
import hashlib
import json
from dataclasses import dataclass
from typing import Mapping

from actions import attempting, boredom, celebrating, defending, dread, driven, grieving, exploring, food, healer, leisure, lost, market, medicine, money, potion, scarcity, searching, sickness, sleeping, strain, visiting, watching, weather
from motivation.goals import GOALS, serves

IDLE_BELOW = 15
# The pull of buying something they told someone they would bring.
ERRAND = 60
# Going where someone they keep away from was last seen, or where someone who asked for distance is. Sleep and food matter more.
DISTANCE, UNWANTED = 40, 25
# How much being bored of something holds them back from it.
BORED_WEIGHT = .5
# The pull of doing what they had planned for this part of the day.
PLANNED = 15
# Shared activities they can come to like more with one person than another. A meal is a meal, at camp or at the inn.
SAME = dict(study="study", train="train", gather="gather", work="work", mine="mine", eat="eat", dine="eat", rest="rest") | {watching.KIND: "keep watch"} | {kind: kind for kind in leisure.KINDS}
# How much more an activity appeals when it serves their own goal. Buying supplies or work needs a stronger pull than a habit.
GOAL_BONUS = {"study": 10, "train": 10, "fish": 10, "make music": 10, "explore": 0} | dict.fromkeys(("gather", market.FOOD, "work", "mine"), 15) | {market.BANDAGES: 40, market.MEDICINE: 60}


@dataclass(frozen=True)
class Score:
    kind: str
    total: int
    parts: Mapping[str, int]
    place: str = "camp"


def regard(bond):
    return bond["trust"] + bond["friendship"] - 100 - 2*bond["resentment"]


def liking(view, other, kind):
    """What doing this with them adds or takes away, from -10 to 10. No liking outweighs a wish for distance."""
    value = view.attributes.get("liking", {}).get(SAME.get(kind), {}).get(other, 50)
    apart = other in view.attributes.get("distance", ()) or other in view.attributes.get("unwanted", ())
    return min(0 if apart else 10, max(-10, round((value-50)*.3)))


def rest(a):
    tired = max(a["fatigue"], 100 - a["energy"], 100 - a["health"])
    return dict(need=.7*tired + .1*a["stress"] + .1*a["pain"], illness=sickness.REST_WEIGHT*a.get("illness", 0),
                feelings=.1*a["sadness"] + .1*a["anxiety"])


def sleep(a):
    tired = max(a["fatigue"], sleeping.MAXIMUM - a["energy"])
    return dict(sleepiness=sleeping.SLEEPY_WEIGHT*a["sleepiness"], illness=sickness.SLEEP_WEIGHT*a.get("illness", 0), tired=sleeping.TIRED_WEIGHT*tired,
                drive=-sleeping.DRIVE_WEIGHT*a["motivation"], anxiety=-sleeping.ANXIETY_WEIGHT*a["anxiety"])


def drive(a):
    return .1*(a["motivation"]-50) - .1*a["sadness"] - .1*a["fear"]


def study(a):
    return dict(interest=.25*a["curiosity"] + .25*a["knowledge"],
                personality=.3*a["caution"] + .1*a["compassion"],
                growth=.1*(100-a["confidence"]), feelings=drive(a) - .15*a["anger"],
                illness=-sickness.STUDY_WEIGHT*a.get("illness", 0))


def train(a):
    return dict(interest=.25*a["combat"] + .25*a["courage"],
                personality=.3*a["pride"] + .2*a["duty"],
                growth=.1*(100-a["confidence"]), feelings=drive(a) + .15*a["anger"] + .1*a["excitement"])


def eat(a):
    parts = dict(hunger=food.EAT_URGENCY * a["hunger"] - food.EAT_FROM)
    if a.get("starved"):
        parts["starved"] = a["starved"]["weight"]
    if a.get("scarce") or a.get("dear"):
        # The hungrier they are, the less they hold back for the others.
        parts["leave"] = -(scarcity.COMPASSION_WEIGHT*a["compassion"] + scarcity.DUTY_WEIGHT*a["duty"]) * (100-a["hunger"])/50
    if a.get("pacts") and a["hunger"] < scarcity.PACT_HUNGER:
        parts["pact"] = -scarcity.PACT_WEIGHT*(a["duty"] + a.get("loyalty", 50))
    return parts


def gather(a):
    stock = a.get("food")
    shortage = max(0, food.SHORT + 1 - stock) if stock is not None else 0
    urgency = food.EMPTY_HUNGER_WEIGHT if stock == 0 else food.HUNGER_WEIGHT
    return dict(supplies=food.SHORTAGE_WEIGHT * shortage, hunger=urgency * a["hunger"],
                personality=food.DUTY_WEIGHT*a["duty"] + food.COMPASSION_WEIGHT*a["compassion"],
                interest=food.ADVENTURE_WEIGHT*a["adventure"], yields=-scarcity.POOR_HARVEST if a.get("scarce") else 0,
                tired=-food.TIRED_WEIGHT*max(a["sleepiness"], 100-a["energy"]))


def target(a):
    """The coins they want to have, more than usual when saving up is their goal."""
    return max(money.SAVINGS, GOALS[a["goal"]["key"]].held.get("coins", 0)) if a.get("goal") else money.SAVINGS


def work(a):
    return dict(savings=money.NEED_WEIGHT*(target(a)-a.get("coins", 0)), duty=money.DUTY_WEIGHT*a["duty"],
                interest=money.WEALTH_WEIGHT*a["wealth"],
                tired=-money.TIRED_WEIGHT*max(a["sleepiness"], 100-a["energy"]))


def dine(a):
    # The fewer coins, the more a meal costs them. Short camp stores are better left to the others.
    stock = a.get("food")
    return dict(hunger=food.EAT_URGENCY * a["hunger"] - food.EAT_FROM, price=-max(0, money.THRIFT-a.get("coins", 0)),
                supplies=money.SPARE_STORES if stock is not None and stock <= food.SHORT else 0,
                interest=money.COMFORT_WEIGHT*a["comfort"])


def spare(a, need):
    """Too few coins always hold them back. Coins to spare only matter as far as there is a need, from 0 to 1."""
    value = market.SPARE_WEIGHT*(min(a.get("coins", 0), money.SAVINGS)-market.SPARE_FROM)
    return value*need if value > 0 else value


def buy_food(a):
    stock = a.get("food")
    shortage = max(0, food.SHORT + 1 - stock) if stock is not None else 0
    return dict(supplies=market.SHORTAGE_WEIGHT*shortage, hunger=food.HUNGER_WEIGHT*a["hunger"],
                spare=spare(a, shortage/(food.SHORT+1)), price=-scarcity.HIGH_PRICE if a.get("dear") else 0,
                personality=market.DUTY_WEIGHT*a["duty"] + market.COMPASSION_WEIGHT*a["compassion"],
                tired=-food.TIRED_WEIGHT*max(a["sleepiness"], 100-a["energy"]))


def buy_bandages(a):
    return dict(injured=market.INJURED*min(2, a.get("injured", 0)), owned=-market.OWNED*a.get("bandages", 0),
                spare=spare(a, min(1, a.get("injured", 0))),
                personality=market.COMPASSION_WEIGHT*a["compassion"] + market.CAUTION_WEIGHT*a["caution"],
                tired=-food.TIRED_WEIGHT*max(a["sleepiness"], 100-a["energy"]))


def buy_medicine(a):
    # Each dose in hand already covers one person.
    need = max(0, min(2, a.get("sick", 0) + (a.get("illness", 0) >= sickness.VISIBLE) - a.get("medicine", 0)))
    return dict(sick=market.SICK*need, spare=spare(a, min(1, need)),
                personality=market.COMPASSION_WEIGHT*a["compassion"] if need else 0,
                tired=-food.TIRED_WEIGHT*max(a["sleepiness"], 100-a["energy"]))


def take_medicine(a):
    return dict(illness=sickness.TAKE_WEIGHT*a["illness"])


def frightened(a):
    return max(0, a["fear"]-potion.FEAR_FROM)


def drink_potion(a):
    # Fear alone is enough, hurt or not.
    return dict(wounds=potion.WOUND_WEIGHT*max(0, 100-potion.WOUND_FROM-a["health"]), fear=potion.FEAR_WEIGHT*frightened(a))


def buy_potion(a):
    need = min(1, (frightened(a) + max(0, 60-a["health"]))/30)
    return dict(fear=potion.FEAR_WEIGHT*frightened(a), wounds=.5*max(0, 60-a["health"]), owned=-potion.OWNED*a.get("potions", 0), spare=spare(a, need),
                tired=-food.TIRED_WEIGHT*max(a["sleepiness"], 100-a["energy"]))


def see_healer(a):
    return dict(wounds=healer.WOUND_WEIGHT*max(0, healer.HURT-a["health"]), illness=healer.ILL_WEIGHT*a.get("illness", 0), spare=spare(a, 1),
                tired=-food.TIRED_WEIGHT*max(a["sleepiness"], 100-a["energy"]))


def search(a):
    return dict(worry=searching.WORRY + searching.HOURS_WEIGHT*min(searching.MOST_HOURS, max(m["hours"] for m in a["absent"].values())),
                personality=searching.COMPASSION_WEIGHT*a["compassion"],
                tired=-searching.TIRED_WEIGHT*max(a["sleepiness"], 100-a["energy"]))


def watch(a):
    return dict(worry=watching.WORRY, personality=watching.CAUTION_WEIGHT*a["caution"] + watching.DUTY_WEIGHT*a["duty"], interest=.2*a["courage"],
                tired=-.3*max(a["sleepiness"], a["fatigue"]))


def prepare(a):
    return dict(danger=30, personality=.35*a["caution"] + .4*a["duty"], tired=-.3*max(a["sleepiness"], a["fatigue"]))


def wounded(a):
    return max(0, 70-a["health"]) + .2*a["fatigue"]


def defend(a):
    return dict(personality=.4*a["courage"] + .5*a["duty"] + .2*a["combat"] + .2*a["pride"], fear=-.3*a["fear"], wounds=-wounded(a))


def hide(a):
    return dict(danger=20, personality=.5*a["caution"], fear=.2*a["fear"], wounds=.4*wounded(a))


def flee(a):
    return dict(danger=15, personality=.4*a["caution"] - .2*a.get("loyalty", 50), fear=.4*a["fear"], wounds=.3*wounded(a))


def meet(a):
    return dict(novelty=visiting.NOVELTY, interest=visiting.CURIOSITY_WEIGHT*a["curiosity"], personality=visiting.SOCIABLE_WEIGHT*a["sociability"], lonely=.4*a["loneliness"])


def trinket(a):
    return dict(novelty=visiting.GIFT, personality=.4*a["compassion"] + .2*a["sociability"], price=1.5*(min(a["coins"], 40)-24))


def repair(a):
    return dict(savings=visiting.PAY_WEIGHT*(money.SAVINGS-a["coins"]), duty=.2*a["duty"], interest=30 + .2*a["wealth"],
                tired=-money.TIRED_WEIGHT*max(a["sleepiness"], 100-a["energy"]))


def celebrate(a):
    return dict(novelty=celebrating.NOVELTY, personality=celebrating.SOCIABLE_WEIGHT*a["sociability"] - celebrating.CAUTION_WEIGHT*a["caution"],
                interest=celebrating.CURIOSITY_WEIGHT*a["curiosity"], lonely=celebrating.LONELY_WEIGHT*a["loneliness"],
                grief=-celebrating.GRIEF_WEIGHT*a.get("grief", 0), tired=-money.TIRED_WEIGHT*max(0, a["fatigue"]-50))


def shelter(a):
    return dict(need=.6*max(a["fatigue"], a["sleepiness"], 100-a["energy"], a["pain"]), personality=.3*a["patience"])


def call_out(a):
    return dict(fear=.4*a["fear"], personality=25 + .2*a["sociability"])


def forage(a):
    return dict(hunger=1.2*a["hunger"] - food.EAT_FROM)


def try_home(a):
    return dict(personality=20 + .3*a["courage"] + .2*a["adventure"], tired=-.5*max(a["fatigue"], 100-a["energy"]))


def explore(a):
    return dict(goal=25, interest=.3*a["adventure"] + .2*a["curiosity"], tired=-food.TIRED_WEIGHT*max(a["sleepiness"], 100-a["energy"]))


def attempt(a):
    return dict(goal=45, personality=.2*a["courage"] + .2*a["confidence"], tired=-.6*max(a["fatigue"], a["sleepiness"], 100-a["energy"]))


def fun(a):
    """How much they need a change, from what they are bored of and how stressed they are."""
    return dict(change=.4*max((dull["level"] for dull in a.get("bored", {}).values()), default=0) + .15*a["stress"], grief=-.3*a.get("grief", 0),
                tired=-.3*max(a["fatigue"], a["sleepiness"], a["pain"], 100-a["energy"]), illness=-sickness.STUDY_WEIGHT*a.get("illness", 0))


def fish(a):
    return fun(a) | dict(personality=.25*a["patience"], interest=.15*a["adventure"], supplies=5 if a.get("food") is not None and a["food"] <= food.SHORT else 0)


def swim(a):
    return fun(a) | dict(personality=.1*a["courage"], interest=.3*a["adventure"])


def dice(a):
    return fun(a) | dict(personality=.35*a["sociability"], lonely=.15*a["loneliness"])


def music(a):
    return fun(a) | dict(personality=.2*a["sociability"] + .2*a["compassion"], feelings=.15*a["sadness"])


# What draws an NPC to each activity. Every activity needs its own entry.
APPEAL = dict(sleep=sleep, rest=rest, study=study, train=train, eat=eat, gather=gather, work=work, mine=lambda a: dict(work(a), pay=9), dine=dine) | {
    market.FOOD: buy_food, market.BANDAGES: buy_bandages, market.MEDICINE: buy_medicine, medicine.KIND: take_medicine,
    market.POTION: buy_potion, potion.KIND: drink_potion, healer.KIND: see_healer,
    visiting.MEET: meet, visiting.TRINKET: trinket, visiting.JOB: repair, celebrating.KIND: celebrate, exploring.KIND: explore, attempting.KIND: attempt,
    defending.PREPARE: prepare, defending.DEFEND: defend, defending.HIDE: hide, defending.FLEE: flee,
    leisure.FISH: fish, leisure.SWIM: swim, leisure.DICE: dice, leisure.MUSIC: music,
    searching.KIND: search, watching.KIND: watch, lost.SHELTER: shelter, lost.CALL: call_out, lost.HOME: try_home, lost.FORAGE: forage}


def score(view, action, recent) -> Score:
    a = view.attributes
    kind = action.kind
    parts = APPEAL[kind](a)
    if a.get("goal") and serves(a["goal"], kind) and kind in GOAL_BONUS:
        parts["goal"] = parts.get("goal", 0) + GOAL_BONUS[kind]
    if kind in a.get("errands", ()):
        parts["promise"] = ERRAND
    if (plan := a.get("plan")) and plan["kind"] == kind and plan["begins"] <= view.minute:
        parts["planned"] = PLANNED
    if dull := a.get("bored", {}).get(kind):
        parts["bored"] = -BORED_WEIGHT*dull["level"]
    if kind == "gather":
        # Someone already seen heading to the forest can cover a small shortage.
        parts["coverage"] = -food.FOREST_COVERAGE * sum(
            m.place == action.place and m.kind == "whereabouts" for m in view.memories)
    if kind == searching.KIND:
        parts["bond"] = searching.BOND_WEIGHT*max(regard(view.relationships[n]) for n in a["absent"])
        if action.place in a["searched"]:
            parts["searched"] = -searching.SEARCHED
        # Everyone has their own idea of where to look first.
        parts["hunch"] = hashlib.sha256((view.actor+action.place).encode()).digest()[0] % 8
    if kind in (market.BANDAGES, market.MEDICINE, market.POTION):
        # Someone already seen heading to town may well be buying the same thing.
        parts["coverage"] = -market.TOWN_COVERAGE * sum(
            m.place == action.place and m.kind == "whereabouts" for m in view.memories)
    if kind == "dine" and view.location == "camp" and a.get("food"):
        parts["walk"] = -money.WALK_COST
    if a.get("raid"):
        parts = {key: round(value) for key, value in parts.items() if round(value)}
        return Score(kind, sum(parts.values()), parts, action.place)
    if grieving.heavy(a):
        if kind in ("eat", "dine") and not grieving.appetite(a):
            parts["grief"] = -.8*a["grief"]
        elif kind in (*driven.BUSY, "sleep"):
            parts["grief"] = (.3 if kind == "sleep" else .15)*a["grief"]
    if harm := strain.effects(a, kind, action.place):
        parts["strain"] = harm["health"] - harm["pain"]
    if scare := dread.at(a, action.place):
        parts["dread"] = -scare["weight"]
    if a.get("storm") and action.place != view.location:
        parts["storm"] = -weather.STAY_IN
    if a.get("clouds") and kind in ("gather", market.FOOD):
        parts["clouds"] = weather.STOCK_UP
    if sleeping.night(view.minute):
        if kind == "sleep":
            parts["night"] = sleeping.NIGHT_BONUS
        elif kind in ("train", "study", "gather", "work", "mine", searching.KIND, visiting.MEET, visiting.TRINKET, visiting.JOB, exploring.KIND, attempting.KIND):
            parts["night"] = -sleeping.NIGHT_COST
    elif kind == "sleep" and sleeping.dark(view.minute):
        parts["evening"] = sleeping.DUSK_BONUS
    if kind not in ("rest", "sleep"):
        parts["cost"] = -(action.cost/100)*a["fatigue"]
        parts["repeat"] = -5*recent.count(kind) if kind != searching.KIND else 0
    parts = {key: round(value) for key, value in parts.items() if round(value)}
    tenths = 0
    for memory in view.memories:
        if memory.kind != "whereabouts" or memory.place != action.place:
            continue
        tenths += regard(view.relationships[memory.subject]) + 10 * view.warmth.get(memory.subject, 0)
    # Those who said they would be there meanwhile. A plan can change, so it counts for less than seeing them.
    seen = {m.subject for m in view.memories if m.kind == "whereabouts"}
    coming = {name for name, plan in a.get("ahead", {}).items() if plan["place"] == action.place and name not in seen
              and plan["begins"] < view.minute+action.duration_minutes and view.minute < plan["ends"]}
    tenths += sum(regard(view.relationships[name]) / 2 for name in sorted(coming))
    company = round(max(-20, min(10, tenths/10)))
    if company:
        parts["company"] = company
    around = {m.subject for m in view.memories if m.kind == "whereabouts" and m.place == action.place}
    there = around | coming
    # Only the best company counts, so a crowd does not win by its size.
    if liked := max((round(liking(view, name, kind) / (1 if name in around else 2)) for name in there), default=0):
        parts["liking"] = liked
    for key, cost in (("distance", DISTANCE), ("unwanted", UNWANTED)):
        if there & set(a.get(key, ())):
            parts[key] = -cost // (2 if kind in ("sleep", "eat", "dine", medicine.KIND, potion.KIND) else 1)
    return Score(kind, sum(parts.values()), parts, action.place)


SPREAD_WEIGHTS = dict(adventure=.03, courage=.03, curiosity=.03, excitement=.03,
                      caution=-.16, patience=-.05, duty=-.10)


def spread(traits):
    width = 8 + sum(weight * traits[name] for name, weight in SPREAD_WEIGHTS.items())
    return max(3, min(12, round(width)))


def pull(parts):
    """What the people at a place add or take away."""
    return sum(parts.get(key, 0) for key in ("company", "liking", "distance", "unwanted"))


def choose(scores, seed, actor, minute, traits=None):
    width = spread(traits) if traits is not None else 5
    top = max((s.total for s in scores), default=0)
    candidates = [s for s in scores if s.total >= max(IDLE_BELOW, top-width)]
    if len(candidates) < 2:
        return (candidates[0].kind if candidates else None), {}
    impulses = {}
    for s in candidates:
        data = json.dumps([seed, "activity", actor, minute, s.kind])
        impulses[s.kind] = int(hashlib.sha256(data.encode()).hexdigest(), 16) % (2*width + 1) - width
    winner = min(candidates, key=lambda s: (-s.total-impulses[s.kind], -s.total, s.kind))
    return winner.kind, impulses
