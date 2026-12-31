"""What will change soon if they carry on as they are."""
from dataclasses import replace
from math import ceil

from actions import food, grieving, lost, market, sleeping


def described(view, people):
    a = view.attributes
    soon = []
    if view.location == "camp" and a.get("food") is not None:
        meals = a["food"] // food.MEAL
        if 0 < meals < people:
            soon.append((0, f"Food at camp covers {meals} meal{'s' if meals != 1 else ''} for {people} people."))

    for need, limit, rise, unless in (
            ("hunger", food.DRAIN_FROM, food.AWAKE_RATE, "do not eat"),
            ("sleepiness", sleeping.DRAIN_FROM, sleeping.RISE, "do not sleep")):
        hours = ceil((limit - a[need]) / rise)
        # Without an appetite nobody thinks of their next meal.
        if 1 <= hours <= 6 and (need != "hunger" or grieving.appetite(a)):
            left = hours*60 - view.minute%60
            when = "about an hour" if left < 90 else f"about {round(left/60)} hours"
            soon.append((left, f"If you {unless}, your {need} will start costing you energy and good mood in {when}."))

    if not lost.is_lost(view) and not a.get("raid"):
        opening = not market.OPENS <= sleeping.hour(view.minute) < market.CLOSES
        hour = market.OPENS if opening else market.CLOSES
        left = (hour*60 - view.minute) % 1440
        if left <= 180:
            visit = replace(view, minute=view.minute+left, attributes=a | {"sold out": ()}) if opening else view
            if any(not market.blocked(visit, kind) for kind in market.GOODS):
                soon.append((left, f"The market in town {'opens' if opening else 'closes'} at {hour:02d}:00."))
    return [line for _, line in sorted(soon)[:2]]
