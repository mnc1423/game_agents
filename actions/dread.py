"""A place where someone was badly hurt or lost stays frightening for a few days, less with every time nothing happens there."""
from . import lost, weather

LASTS = 4 * 1440
# How much it weighs without a model, for someone of average nerve on the day it happened.
WEIGHT = 40
LEAST = 5
FOREST = "forest"


def area(place):
    """The forest is one place to someone who is afraid of it."""
    return FOREST if place in (FOREST, lost.PLACE, *weather.PARTS) else place


def weight(nerve, age, visits):
    left = WEIGHT * nerve * max(0, 1-age/LASTS) / 2**visits
    return round(left) if left >= LEAST else 0


def at(a, place):
    """What makes this place frightening, if anything does."""
    return a.get("dread", {}).get(area(place))
