"""Take an awake break at camp or the inn."""
from world import EVENTS
from motivation.needs import Need
from .base import Action
from .sleeping import BREAK_EFFECTS as EFFECTS, BREAK_MINUTES, MAXIMUM, PLACES

LEGACY_EFFECTS = EVENTS["rest"][1]


def propose(view, goal=None):
    a = view.attributes
    if not a.get("illness") and not any(a[key] > 0 if delta < 0 else a[key] < MAXIMUM for key, delta in EFFECTS.items()):
        return ()
    return tuple(Action("rest", view.actor, BREAK_MINUTES, {Need.REST: -EFFECTS["fatigue"]},
                        0, EFFECTS, place) for place in PLACES)
