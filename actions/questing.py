"""Quests posted at the inn. They take at least two people, who agree on it beforehand and leave together in the morning."""
from dataclasses import dataclass

from . import food, money, sickness

INN = money.PLACE
KIND = "quest"
MOVE = "party:quest"
OPEN = 4 * 1440
MINUTES = 6 * 60
LEAVES = 8 * 60
# The latest anyone can still be asked before the party leaves.
NOTICE = 60
LEAST, MOST = 2, 4
# What someone can ask for on top of an equal share.
EXTRA = 6
EFFECTS = {"fatigue": 35, "energy": -35, "loneliness": -10}
DANGER = ("low", "medium", "high")


@dataclass(frozen=True)
class Quest:
    aim: str
    place: str
    pay: int
    danger: int
    value: str


# Each appeals to a different side of someone.
QUESTS = {"road": Quest("patrol the old road", "old road", 30, 0, "duty"),
          "ruins": Quest("find a child lost in the ruins", "ruins", 48, 1, "compassion"),
          "mine": Quest("drive the wolves out of the old mine", "old mine", 100, 2, "pride")}


def blocked(a):
    """Why someone cannot set out."""
    if a.get("illness", 0) >= sickness.WEAK:
        return "too sick"
    if a["health"] < food.MIN_HEALTH:
        return "too badly hurt"
    if a["fatigue"] >= food.MAX_FATIGUE or a["energy"] < 30:
        return "too tired"


def strength(a, quest):
    """What one person adds: how fit and sure of themselves they are, and how much the cause means to them."""
    return max(5, 30 + .4*a[quest.value] + .2*(a["confidence"]-50) + .1*(a["courage"]-50) - .3*a["fatigue"] - .3*(100-a["health"]) - .3*a.get("illness", 0))


def odds(party, quest):
    """The chance in a hundred that they succeed."""
    return round(max(5, min(95, 50 + 1.2*(sum(strength(a, quest) for a in party) - 45 - 28*quest.danger))))
