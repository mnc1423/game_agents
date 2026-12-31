"""Walk to town and back to buy one thing. Each errand works like any other activity module."""
from motivation.needs import Need
from . import market
from .base import Action


class Errand:
    EFFECTS = {"fatigue": market.EFFORT, "energy": -market.EFFORT}

    def __init__(self, kind, need):
        self.kind, self.need = kind, need

    def blocked(self, view):
        return market.blocked(view, self.kind)

    def propose(self, view, goal=None):
        if self.blocked(view):
            return ()
        return (Action(self.kind, view.actor, market.TRIP_MINUTES, {self.need: market.CARRY[self.kind]},
                       market.EFFORT, self.EFFECTS, market.PLACE),)


food = Errand(market.FOOD, Need.SURVIVAL)
bandages = Errand(market.BANDAGES, Need.SAFETY)
medicine = Errand(market.MEDICINE, Need.SAFETY)
potion = Errand(market.POTION, Need.SAFETY)
