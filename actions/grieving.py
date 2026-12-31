"""Grief after bad news from home, from 0 to 100. It passes within days, and sooner in company."""
from . import food

STARTS = 80
VISIBLE = 25
# From here on it takes away the appetite, and keeps someone in bed or at work beyond what is good for them.
HEAVY = 40
# Someone who has just slept cannot sleep again, however sad.
SLEEPS_FROM = 20
FADES = 15
DAWN = 360
# What the letter does at once, what each morning brings while they grieve, and how much it helps to tell someone.
SHOCK = dict(mood=-25, stress=15, loneliness=10, sadness=40)
MORNING = dict(mood=-10, loneliness=5)
TELLING = 8

# Nobody else learns what a letter said unless they are told.
LETTERS = ("the house where {0} grew up has burned down", "the teacher who raised {0} is gravely ill",
           "the farm where {0} grew up had to be sold", "the friend {0} grew up with is missing at sea")


def shift(node, changes):
    for key, delta in changes.items():
        node[key] = max(0, min(100, node[key]+delta))


def hourly(node, minute):
    """Each morning it weighs a little less."""
    if minute % 1440 == DAWN and node.get("grief", 0):
        shift(node, MORNING | dict(grief=-FADES))


def heavy(a):
    return a.get("grief", 0) >= HEAVY


def appetite(a):
    """Whether they feel like eating. Real hunger wins in the end."""
    return not heavy(a) or a["hunger"] >= food.DRAIN_FROM


def looks(a):
    return "downcast" if a.get("grief", 0) >= VISIBLE else None
