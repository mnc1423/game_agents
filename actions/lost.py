"""What someone lost deep in the forest can do. Nobody else is there, and nothing else is possible until they get back."""
from motivation.needs import Need
from .base import Action

PLACE = "deep forest"
SHELTER, CALL, HOME, FORAGE = "shelter", "call out", "try to get home", "forage"
FORAGING, FOUND = 60, 25
# Below this they have no reason to look for food.
PECKISH = 25
# They always struggle home in the end.
LONGEST = 2 * 1440
# One attempt to get home in this many succeeds.
LUCK = 4
HURT = dict(pain=30, stress=20, fear=25)
HEALTH = 60
HOURLY = 1
STORMY = 2
LOWEST = 25


def is_lost(view):
    return view.location == PLACE


class Choice:
    def __init__(self, kind, minutes, effects, need, energy=0):
        self.kind, self.minutes, self.EFFECTS, self.need, self.energy = kind, minutes, effects, need, energy

    def blocked(self, view):
        if is_lost(view) and view.attributes["energy"] < self.energy:
            return "too tired to walk until you rest"

    def propose(self, view, goal=None):
        if not is_lost(view) or self.blocked(view):
            return ()
        return (Action(self.kind, view.actor, self.minutes, {self.need: 10}, 0, self.EFFECTS, PLACE),)


shelter = Choice(SHELTER, 180, dict(fatigue=-20, energy=15, sleepiness=-35, pain=-3), Need.REST)
call = Choice(CALL, 60, dict(fatigue=4, energy=-3), Need.SAFETY)
home = Choice(HOME, 120, dict(fatigue=15, energy=-15, pain=3), Need.SAFETY, 15)
class Forage(Choice):
    def propose(self, view, goal=None):
        return super().propose(view, goal) if view.attributes["hunger"] >= PECKISH else ()


forage = Forage(FORAGE, FORAGING, dict(hunger=-FOUND, fatigue=4, energy=-3), Need.SURVIVAL)
KINDS = {SHELTER: shelter, CALL: call, HOME: home, FORAGE: forage}


def hourly(node, storm):
    """An hour hurt and out in the open. It never goes below a floor, so nobody dies of it."""
    if node["health"] > LOWEST:
        node["health"] = max(LOWEST, node["health"] - (STORMY if storm else HOURLY))
