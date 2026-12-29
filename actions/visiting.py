"""A traveler staying at the inn, and a job that takes two people."""
from . import food, money, sickness, weather
from .base import Action

INN = money.PLACE
STAYS = 2 * 1440
MEET, TRINKET, JOB = "meet traveler", "buy trinket", "repair bridge"
PRICE = 12
# The job is at the river, takes two people half a day and is open for three days.
SITE = "river"
PAY = 40
SHARE = PAY // 2
JOB_MINUTES = 240
OPEN = 3 * 1440
JOB_EFFORT = 20
# These are only ever done by two people who agreed on it.
JOINT = (JOB,)

TALES = ("an old king still walks the ruins in the north on moonless nights", "a dragon was seen drinking from the lake beyond the hills",
         "a village in the south has paid no taxes for years by pretending to be haunted", "a blind swordmaster in the capital has never lost a duel",
         "the monks in the high pass brew a tea that lets you remember every dream")

# How strongly each factor influences a choice without a model.
NOVELTY = 12
CURIOSITY_WEIGHT = .5
SOCIABLE_WEIGHT = .3
GIFT = 12
PAY_WEIGHT = 2


class Meet:
    EFFECTS = {"mood": 6, "loneliness": -10, "stress": -3}

    def blocked(self, view):
        """Nothing ever stops someone from sitting down with a guest."""

    def propose(self, view, goal=None):
        guest = view.attributes.get("traveler")
        if guest is None or guest.get("met"):
            return ()
        return (Action(MEET, view.actor, 30, {}, 0, self.EFFECTS, INN),)


class Trinket:
    EFFECTS = {"mood": 3}

    def blocked(self, view):
        guest = view.attributes.get("traveler")
        if guest is not None and not guest.get("sold") and view.attributes["coins"] < PRICE:
            return f"it costs {money.count(PRICE)} and you have {view.attributes['coins']}"

    def propose(self, view, goal=None):
        guest = view.attributes.get("traveler")
        if guest is None or guest.get("sold") or self.blocked(view):
            return ()
        return (Action(TRINKET, view.actor, 10, {}, 0, self.EFFECTS, INN),)


class Job:
    EFFECTS = {"fatigue": JOB_EFFORT, "energy": -JOB_EFFORT}

    def blocked(self, view):
        a = view.attributes
        if not a.get("job"):
            return
        if why := weather.closed(view, SITE) or sickness.weak(view):
            return why
        if a["health"] < food.MIN_HEALTH or a["fatigue"] >= food.MAX_FATIGUE or a["energy"] < JOB_EFFORT:
            return "too tired or hurt for half a day of work until you rest"

    def propose(self, view, goal=None):
        if not view.attributes.get("job") or self.blocked(view):
            return ()
        return (Action(JOB, view.actor, JOB_MINUTES, {}, JOB_EFFORT, self.EFFECTS, SITE),)


KINDS = {MEET: Meet(), TRINKET: Trinket(), JOB: Job()}
