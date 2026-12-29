"""What one NPC can do for another who looks hurt, hungry or tired. It takes both of them half an hour."""
from . import food

MINUTES = 30
# What the helper does, and what the other goes through meanwhile.
AIDS = {"tend": "tended", "feed": "fed"}
EFFECTS = {
    "tend": {"fatigue": 2, "mood": 3},
    "tended": {"health": 10, "pain": -15, "gratitude": 10, "mood": 5},
    "feed": {"fatigue": 2, "mood": 3},
    "fed": {"fatigue": -10, "energy": 10, "hunger": -food.FEED_RELIEF, "gratitude": 10, "mood": 5},
}
DOING = {"tend": "treating {}'s wounds", "tended": "having wounds treated by {}",
         "feed": "cooking for {}", "fed": "eating a meal from {}"}
DONE = {"tend": "treated {}'s wounds", "tended": "had wounds treated by {}",
        "feed": "cooked for {}", "fed": "ate a meal from {}"}


def signs(a):
    """What anyone standing nearby can see, by the kind of help it calls for."""
    found = {}
    if a["health"] < 70 or a["pain"] >= 40:
        found["tend"] = "badly hurt" if a["health"] < 50 else "hurt" if a["health"] < 70 else "in pain"
    if a["fatigue"] >= 60:
        found["feed"] = "exhausted" if a["fatigue"] >= 80 else "tired"
    if a["hunger"] >= food.VISIBLE:
        found["feed"] = found["feed"] + " and hungry" if "feed" in found else "hungry"
    return found
