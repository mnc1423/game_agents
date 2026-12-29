"""Buy a meal at the inn. It uses no camp food."""
from motivation.needs import Need
from . import food, money
from .base import Action

EFFECTS = {"hunger": -food.EAT_RELIEF}


def blocked(view):
    coins = view.attributes.get("coins", 0)
    if view.attributes["hunger"] < food.EAT_FROM:
        return "not hungry enough to eat"
    if coins < money.PRICE:
        return f"a meal at the inn costs {money.count(money.PRICE)} and you have {coins}"


def propose(view, goal=None):
    if blocked(view):
        return ()
    return (Action("dine", view.actor, food.EAT_MINUTES, {Need.SURVIVAL: food.EAT_RELIEF}, 0, EFFECTS, money.PLACE),)
