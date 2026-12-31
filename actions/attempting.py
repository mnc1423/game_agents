"""The last step of some goals: one real try after all the practice."""
from motivation.goals import GOALS
from . import sickness, sleeping, weather
from .base import Action

KIND = "attempt"
MINUTES = 60
EFFECTS = {"fatigue": 10, "energy": -10}
# What the result does to someone, beyond the tiring hour itself.
SUCCESS = dict(confidence=12, mood=15, motivation=10, happiness=10, stress=-10)
FAILURE = dict(confidence=-6, mood=-8, stress=8)


def ready(view):
    goal = view.attributes.get("goal")
    return GOALS[goal["key"]] if goal and goal["ready"] else None


def blocked(view):
    a, goal = view.attributes, ready(view)
    if not goal:
        return
    if why := weather.closed(view, goal.place):
        return why
    if goal.place in weather.PARTS and sleeping.night(view.minute):
        return "it is too dark at the water"
    if why := sickness.weak(view):
        return why
    if a["health"] < 30 or a["fatigue"] >= 60 or a["energy"] < 30 or a["pain"] >= 50:
        return "you are too tired or hurt until you rest"


def propose(view, goal=None):
    if blocked(view) or not (goal := ready(view)):
        return ()
    return (Action(KIND, view.actor, MINUTES, {}, 10, EFFECTS, goal.place),)
