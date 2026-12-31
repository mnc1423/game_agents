"""What hard physical work does to someone who is already badly hurt."""
from . import defending, searching, visiting

HURT = 50
# Never below this: overdoing it wears someone down but does not kill them.
LOWEST = 15
# As much health lost, and pain and fatigue gained, when it is done to the end.
TRAINING = dict(health=-10, pain=15, fatigue=10)
LABOR = dict(health=-4, pain=6, fatigue=5)
COST = {"train": TRAINING} | dict.fromkeys(("gather", "work", searching.KIND, visiting.JOB, defending.PREPARE), LABOR)


def effects(a, kind):
    """What is added to the usual effects."""
    if a.get("health", 100) >= HURT or kind not in COST:
        return {}
    cost = COST[kind]
    return cost | dict(health=max(cost["health"], min(0, LOWEST-a["health"])))


def fact(a, kind):
    if not (cost := effects(a, kind)):
        return ""
    lost = f"costs you about {-cost['health']} of your {a['health']} health and " if cost["health"] else ""
    return f". With your wounds this also {lost}adds {cost['pain']} pain and {cost['fatigue']} more fatigue"
