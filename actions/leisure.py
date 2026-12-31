"""Pastimes. Nobody needs them, but they lift the mood and make the same old work less dull."""
from . import food, money, sickness, sleeping, weather
from .base import Action

FISH, SWIM, DICE, MUSIC = "fish", "swim", "play dice", "make music"
# What a whole fishing trip brings home.
CATCH = 1


class Pastime:
    def __init__(self, kind, place, minutes, cost=0, **effects):
        self.kind, self.place, self.minutes, self.cost, self.EFFECTS = kind, place, minutes, cost, effects

    def blocked(self, view):
        a = view.attributes
        if why := weather.closed(view, self.place):
            return why
        if self.place not in weather.PARTS:
            return "you are too tired until you rest" if a["fatigue"] >= food.MAX_FATIGUE or a["energy"] < 10 else None
        if sleeping.night(view.minute):
            return "it is too dark at the water"
        if why := sickness.weak(view):
            return why
        if a["health"] < food.MIN_HEALTH or a["fatigue"] >= food.MAX_FATIGUE or a["energy"] < self.cost:
            return "too tired or hurt for the way there until you rest"

    def propose(self, view, goal=None):
        if self.blocked(view):
            return ()
        return (Action(self.kind, view.actor, self.minutes, {}, self.cost, self.EFFECTS, self.place),)


KINDS = {one.kind: one for one in (
    Pastime(FISH, "river", 120, 5, fatigue=5, energy=-5, mood=5, stress=-12),
    Pastime(SWIM, "waterfall", 60, 10, fatigue=8, energy=-8, mood=8, stress=-8, excitement=4),
    Pastime(DICE, money.PLACE, 60, mood=6, loneliness=-8, stress=-4, excitement=6),
    Pastime(MUSIC, "camp", 60, mood=6, sadness=-5, stress=-6))}
