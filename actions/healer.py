"""The healer in town treats wounds, pain and illness at once. It costs more than medicine and does not always work.

Whoever can still walk goes alone. Someone badly hurt or very sick can be taken there, or have the healer fetched to them."""
from motivation.needs import Need
from . import food, market, money, sickness, weather
from .base import Action

KIND = "see healer"
PLACE = market.PLACE
MINUTES = 150
PRICE = 12
# What the healer sometimes takes on top of the price, if the one who pays has it.
EXTRA = 4
# The healer treats the same person again after this long.
AGAIN = 1440
HURT = 70
# As badly hurt as others can see at a glance.
BADLY = 50
EFFECTS = {"fatigue": market.EFFORT, "energy": -market.EFFORT}
# What comes of a treatment, by how many of 20 visits end that way, and what it does.
GOOD = dict(health=40, pain=-40, illness=-50)
RESULTS = {"well": (12, GOOD), "dear": (3, GOOD), "little": (3, dict(health=8, pain=-5, illness=-8)), "worse": (2, dict(health=-5, pain=15, illness=0))}
# Treatment never takes anyone below this.
LOWEST = 15
# What is left of a visit in memory, after how they met.
FACTS = {"well": "and it helped a lot", "dear": f"and it helped a lot, but the healer took {money.count(EXTRA)} more than agreed",
         "little": "and it hardly helped", "worse": "and felt worse afterwards"}

# How strongly each factor influences a choice without a model.
WOUND_WEIGHT = .6
ILL_WEIGHT = .5


def needed(a):
    """Whether the healer could do anything for them."""
    return a["health"] < HURT or a.get("illness", 0) >= sickness.VISIBLE


def serious(a):
    """Bad enough for anyone to see that they should not go alone."""
    return a["health"] < BADLY or a.get("illness", 0) >= sickness.WEAK


def closed(minute, stormy):
    if stormy:
        return "the storm has closed the road to town"
    if not market.OPENS <= minute//60 % 24 < market.CLOSES:
        return f"the healer sees nobody until {market.OPENS:02d}:00"


def outcome(roll):
    roll %= sum(share for share, _ in RESULTS.values())
    for name, (share, _) in RESULTS.items():
        if roll < share:
            return name
        roll -= share


def blocked(view):
    a = view.attributes
    if not needed(a):
        return "you are not hurt or sick"
    if a.get("treated"):
        return "the healer already treated you within the last day"
    if why := weather.closed(view, PLACE) or closed(view.minute, False):
        return why
    if why := sickness.weak(view):
        return why + ", unless someone takes you there or fetches the healer"
    if a["coins"] < PRICE:
        return f"it costs {money.count(PRICE)} and you have {a['coins']}"
    if a["health"] < food.MIN_HEALTH or a["fatigue"] >= food.MAX_FATIGUE or a["energy"] < market.EFFORT:
        return "too tired or hurt to walk to town alone"


def propose(view, goal=None):
    if blocked(view):
        return ()
    return (Action(KIND, view.actor, MINUTES, {Need.SURVIVAL: GOOD["health"]}, market.EFFORT, EFFECTS, PLACE),)
