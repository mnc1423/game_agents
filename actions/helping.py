"""What one NPC can do for another who looks hurt, sick, hungry, tired or downcast. It takes both of them half an hour."""
from . import food, grieving, healer, money, sickness

MINUTES = 30
# Help that takes someone to town, and how long both are busy with it.
AWAY = ("bring", "brought", "fetch")
HEALER = ("bring", "fetch")
LENGTH = dict.fromkeys(("bring", "brought", "fetch", "fetched"), healer.MINUTES)
# What the helper does, and what the other goes through meanwhile.
AIDS = {"tend": "tended", "feed": "fed", "buy": "bought", "nurse": "nursed", "comfort": "comforted", "bring": "brought", "fetch": "fetched"}
EFFECTS = {
    "tend": {"fatigue": 2, "mood": 3},
    "tended": {"health": 10, "pain": -15, "gratitude": 10, "mood": 5},
    "nurse": {"fatigue": 2, "mood": 3},
    "nursed": {"illness": -10, "stress": -5, "gratitude": 10, "mood": 5},
    "comfort": {"mood": 2, "loneliness": -5},
    "comforted": {"grief": -10, "stress": -5, "loneliness": -10, "gratitude": 10, "mood": 8},
    # What the healer does comes on top, in simulation/healing.py.
    "bring": {"fatigue": 8, "energy": -8, "mood": 3},
    "brought": {"fatigue": 8, "gratitude": 10, "mood": 3},
    "fetch": {"fatigue": 8, "energy": -8, "mood": 3},
    "fetched": {"gratitude": 10, "mood": 3},
    "buy": {"mood": 3},
    "bought": {"hunger": -food.EAT_RELIEF, "gratitude": 10, "mood": 5},
    "feed": {"fatigue": 2, "mood": 3},
    # Not help anyone offers: a frightened person simply gets behind someone. What it does depends on who that is.
    "hide behind": {},
    "fed": {"fatigue": -10, "energy": 10, "hunger": -food.FEED_RELIEF, "gratitude": 10, "mood": 5},
}
DOING = {"tend": "treating {}'s wounds", "tended": "having wounds treated by {}",
         "feed": "cooking for {}", "fed": "eating a meal from {}",
         "buy": "buying {} a meal", "bought": "eating a meal paid for by {}",
         "nurse": "looking after {}, who is sick", "nursed": "being looked after by {} while sick",
         "comfort": "keeping {} company", "comforted": "being kept company by {}",
         "bring": "taking {} to the healer", "brought": "being taken to the healer by {}",
         "fetch": "fetching the healer for {}", "fetched": "waiting for {} to fetch the healer", "hide behind": "hiding behind {}"}
DONE = {"tend": "treated {}'s wounds", "tended": "had wounds treated by {}",
        "feed": "cooked for {}", "fed": "ate a meal from {}",
        "buy": "bought {} a meal", "bought": "ate a meal paid for by {}",
        "nurse": "looked after {}, who was sick", "nursed": "was looked after by {} while sick",
        "comfort": "kept {} company", "comforted": "was kept company by {}",
        "bring": "took {} to the healer", "brought": "was taken to the healer by {}",
        "fetch": "fetched the healer for {}", "fetched": "waited while {} fetched the healer", "hide behind": "hid behind {}"}


def wanted(a, place):
    """The kinds of help that suit someone here. The inn sells meals, so hungry people there need a payer, not a cook."""
    found = signs(a)
    if place == money.PLACE and a["hunger"] >= food.VISIBLE:
        found["buy"] = found.pop("feed")
    if healer.serious(a) and place in ("camp", money.PLACE):
        # The healer only comes to camp.
        found |= dict.fromkeys(HEALER if place == "camp" else HEALER[:1], found.get("tend") if a["health"] < healer.BADLY else found["nurse"])
    return found


def signs(a):
    """What anyone standing nearby can see, by the kind of help it calls for."""
    found = {}
    if a["health"] < 70 or a["pain"] >= 40:
        found["tend"] = "badly hurt" if a["health"] < 50 else "hurt" if a["health"] < 70 else "in pain"
    if a["fatigue"] >= 60:
        found["feed"] = "exhausted" if a["fatigue"] >= 80 else "tired"
    if a["hunger"] >= food.VISIBLE:
        found["feed"] = found["feed"] + " and hungry" if "feed" in found else "hungry"
    if looks := sickness.looks(a):
        found["nurse"] = looks
    if looks := grieving.looks(a):
        found["comfort"] = looks
    return found
