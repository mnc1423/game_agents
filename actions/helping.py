"""What one NPC can do for another who looks hurt, sick, hungry, tired or downcast. It takes both of them half an hour."""
from . import food, grieving, money, sickness

MINUTES = 30
# What the helper does, and what the other goes through meanwhile.
AIDS = {"tend": "tended", "feed": "fed", "buy": "bought", "nurse": "nursed", "comfort": "comforted"}
EFFECTS = {
    "tend": {"fatigue": 2, "mood": 3},
    "tended": {"health": 10, "pain": -15, "gratitude": 10, "mood": 5},
    "nurse": {"fatigue": 2, "mood": 3},
    "nursed": {"illness": -10, "stress": -5, "gratitude": 10, "mood": 5},
    "comfort": {"mood": 2, "loneliness": -5},
    "comforted": {"grief": -10, "stress": -5, "loneliness": -10, "gratitude": 10, "mood": 8},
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
         "comfort": "keeping {} company", "comforted": "being kept company by {}", "hide behind": "hiding behind {}"}
DONE = {"tend": "treated {}'s wounds", "tended": "had wounds treated by {}",
        "feed": "cooked for {}", "fed": "ate a meal from {}",
        "buy": "bought {} a meal", "bought": "ate a meal paid for by {}",
        "nurse": "looked after {}, who was sick", "nursed": "was looked after by {} while sick",
        "comfort": "kept {} company", "comforted": "was kept company by {}", "hide behind": "hid behind {}"}


def wanted(a, place):
    """The kinds of help that suit someone here. The inn sells meals, so hungry people there need a payer, not a cook."""
    found = signs(a)
    if place == money.PLACE and a["hunger"] >= food.VISIBLE:
        found["buy"] = found.pop("feed")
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
