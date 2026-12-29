"""Weather rules. Only people outdoors see clouds gather, but nobody awake can miss a storm."""
import json

# The deep forest beyond the gathering grounds has three parts to search.
PARTS = ("waterfall", "river", "old quarry")
OUTDOORS = ("camp", "forest", "training ground", "town", "deep forest", *PARTS)
CLOSED = ("forest", "training ground", "town", *PARTS)
WARNING = 120
SHORTEST = 12 * 60
LONGEST = 24 * 60
SOAKED = dict(fatigue=5, mood=-5)

# How strongly the weather influences a solo choice.
STAY_IN = 15
STOCK_UP = 15


def now(db):
    """The weather if it is anything but clear, as its phase ("clouds" or "storm"), id and start."""
    row = db.execute("SELECT value FROM meta WHERE key='weather'").fetchone()
    return json.loads(row[0]) if row else {}


def closed(view, place):
    if view.attributes.get("storm") and place in CLOSED:
        return "the storm has closed the road to town" if place == "town" else f"the storm has closed the {place}"
