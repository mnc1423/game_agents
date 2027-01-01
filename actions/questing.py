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
DANGER = ("low", "medium", "high", "very high", "severe")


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


MOMENTS = {
    "road": ("Half the bridge over the river has collapsed.", "A trader lies hurt beside an overturned cart on the old road."),
    "ruins": ("A child calls for help from behind a cracked wall.", "The floor of the hall gives way under {name}."),
    "mine": ("A second pack of wolves comes out of a side tunnel.", "A rockfall cuts {name} off from the others in the mine."),
}


STORIES = {"road": ("road", "hideout", "wagon"),
           "ruins": ("ruins", "relic", "vault"),
           "mine": ("mine", "tunnel", "rescue")}

CHAPTERS = QUESTS | {
    "hideout": Quest("find the bandits' hideout on the old road", "old road", 52, 1, "duty"),
    "wagon": Quest("guard the traders' wagon on the way to town", "old road", 80, 2, "duty"),
    "relic": Quest("bring back the stone the child saw under the ruins", "ruins", 76, 2, "compassion"),
    "vault": Quest("seal the broken vault under the ruins", "ruins", 110, 3, "compassion"),
    "tunnel": Quest("drain the flooded tunnel in the old mine", "old mine", 120, 3, "pride"),
    "rescue": Quest("rescue the miners trapped beyond the tunnel", "old mine", 140, 4, "pride"),
}

SCENES = MOMENTS | {
    "hideout": ("The trail splits at a dry stream.", "A lookout spots {name} among the trees."),
    "wagon": ("An arrow hits the wagon wheel.", "The horses bolt as {name} crosses the bridge."),
    "relic": ("The stone is wedged under a pillar.", "A stair breaks under {name}."),
    "vault": ("The hinges tear loose from the vault door.", "Cold water rises around {name}."),
    "tunnel": ("A timber snaps above {name}.", "Water bursts through the dam."),
    "rescue": ("The miners fall silent behind the rubble.", "The rope ladder breaks below {name}."),
}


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
    return round(max(5, min(95, 50 + 1.2*(sum(strength(a, quest) for a in party) - 45 - 28*min(2, quest.danger) - 5*max(0, quest.danger-2)))))
