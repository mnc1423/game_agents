"""Daily rhythm, including recovery during an awake break."""
from motivation.needs import Need
from . import grieving, sickness
from .base import Action

NIGHT = 22
DAWN = 6
DUSK = 21
NOON = 12
EVENING = 18
NIGHT_FROM = 30
DAY_FROM = 75
EXHAUSTED = 80
LOW_ENERGY = 20
RISE = 4
DRAIN_FROM = 85
DRAIN = 2
MAXIMUM = 100
MINUTES = 480
EFFECTS = dict(sleepiness=-100, fatigue=-80, energy=80, stress=-15, pain=-10, health=20)
BREAK_MINUTES = 60
BREAK_EFFECTS = dict(fatigue=-8, energy=6, stress=-2, pain=-1, health=2)
PLACES = ("camp", "inn")

SLEEPY_WEIGHT = .3
TIRED_WEIGHT = .2
NIGHT_BONUS = 55
DUSK_BONUS = 25
NIGHT_COST = 12
DRIVE_WEIGHT = .15
ANXIETY_WEIGHT = .2


def hour(minute):
    return minute // 60 % 24


def night(minute):
    return hour(minute) >= NIGHT or hour(minute) < DAWN


def dark(minute):
    return hour(minute) >= DUSK or hour(minute) < DAWN


def hourly(node):
    node["sleepiness"] = min(MAXIMUM, node["sleepiness"] + RISE)
    if node["sleepiness"] >= DRAIN_FROM:
        for key in ("energy", "mood"):
            node[key] = max(0, node[key] - DRAIN)


def blocked(view):
    a = view.attributes
    if a["fatigue"] >= EXHAUSTED or a["energy"] <= LOW_ENERGY or sickness.weak(view):
        return
    if grieving.heavy(a) and a["sleepiness"] >= grieving.SLEEPS_FROM:
        return
    threshold = NIGHT_FROM if night(view.minute) else DAY_FROM
    if a["sleepiness"] < threshold:
        return (f"Sleep requires sleepiness of at least {threshold}, "
                f"fatigue of at least {EXHAUSTED}, or energy of {LOW_ENERGY} or less")


def propose(view, goal=None):
    if blocked(view):
        return ()
    return tuple(Action("sleep", view.actor, MINUTES, {Need.REST: -EFFECTS["sleepiness"]},
                        0, EFFECTS, place) for place in PLACES)
