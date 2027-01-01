"""What hard physical work does to someone who is already badly hurt or worn out."""
from . import attempting, defending, driven, exploring, questing, searching, visiting

HURT = 50
# Never below this: overdoing it wears someone down but does not kill them.
LOWEST = 15
# As much health lost, and pain and fatigue gained, when it is done to the end.
TRAINING = dict(health=-10, pain=15, fatigue=10)
LABOR = dict(health=-4, pain=6, fatigue=5)
COST = (dict.fromkeys(("train", questing.KIND), TRAINING)
        | dict.fromkeys(("gather", "work", "mine", searching.KIND, exploring.KIND, visiting.JOB, defending.PREPARE), LABOR))
# Lifting a stone or running a course is hard work. Casting a spell or reciting a book is not.
PHYSICAL = "training ground"


def effects(a, kind, place=None):
    """What is added to the usual effects."""
    cost = LABOR if kind == attempting.KIND and place == PHYSICAL else COST.get(kind)
    # A little slack, since a sleepy person loses some energy on the way.
    if not cost or a.get("health", 100) >= HURT and not driven.beyond(a, kind, 4):
        return {}
    return cost | dict(health=max(cost["health"], min(0, LOWEST-a["health"])))


def fact(a, kind, place=None):
    if not (cost := effects(a, kind, place)):
        return ""
    lost = f"costs you about {-cost['health']} of your {a['health']} health and " if cost["health"] else ""
    return f". {'With your wounds' if a['health'] < HURT else 'So tired,'} this also {lost}adds {cost['pain']} pain and {cost['fatigue']} more fatigue"
