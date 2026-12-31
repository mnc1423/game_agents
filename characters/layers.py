"""Persistent traits and recovery on game-clock boundaries."""
from characters.attributes import DEFAULTS, GROUPS

LONG = GROUPS["Personality"].keys() | GROUPS["Interests"].keys()
MEDIUM = {"confidence", "motivation", "resilience", "self_esteem", "hope"}
SHORT = GROUPS["Emotions"].keys() | {"stress"}
LEARNED_LIMIT = 20
# Fear outlasts the wound that caused it.
RECOVERY = ((60, .11, SHORT - {"fear"}), (60, .04, {"fear"}), (360, .12, MEDIUM))


def normal(node, key):
    value = DEFAULTS[key]
    if key in ("mood", "happiness", "hope"):
        value += (.4 if key == "hope" else .3) * (node["optimism"] - 50)
    elif key == "confidence":
        value += .3 * (node["courage"] - 50)
    return max(0, min(100, round(value)))


def fade(node, before, after):
    changed = False
    for minute in range((before // 60 + 1) * 60, after + 1, 60):
        moved = False
        for interval, rate, keys in RECOVERY:
            if minute % interval:
                continue
            for key in keys:
                gap = normal(node, key) - node[key]
                if gap:
                    step = min(abs(gap), max(1, round(abs(gap) * rate)))
                    node[key] += step if gap > 0 else -step
                    moved = changed = True
        if not moved and minute % 360 == 0:
            break
    return changed


def learn(node, key, delta):
    core = node["core"][key]
    old = node[key]
    value = max(core - LEARNED_LIMIT, min(core + LEARNED_LIMIT, old + delta))
    node[key] = max(0, min(100, value))
    return node[key] - old
