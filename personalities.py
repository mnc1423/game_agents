"""Character values and the stakes of each invitation."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Personality:
    voice: str
    caution: int
    compassion: int
    pride: int
    duty: int


WIZARD = Personality(
    "A watchful wizard. Speak quietly and directly to Knight. "
    "Use understated, practical instructions. No slogans.",
    caution=30, compassion=36, pride=0, duty=10)
KNIGHT = Personality(
    "A proud knight. Use a punchy first-person promise. "
    "Sound competitive, even when tired.",
    caution=8, compassion=12, pride=32, duty=24)


@dataclass(frozen=True)
class Mission:
    name: str
    value: str
    stake: str


MISSIONS = {
    "patrol": Mission("Forest patrol", "duty", "keeping the road safe"),
    "rescue": Mission("Lost child", "compassion", "finding a child before dark"),
    "duel": Mission("Arena challenge", "pride", "winning the crowd's respect"),
}


def refusal_cause(margin, fatigue, caution, social, morale, modifiers):
    """Name what drove a refusal so dialogue can state the same reason as the vote."""
    drags = {"relationship": social + modifiers.get("bond", 0), "morale": morale,
             **{k: v for k, v in modifiers.items() if k != "bond"}}
    worst = min(drags, key=drags.get)
    # A strong personal objection wins if the character would have joined without it.
    if drags[worst] <= -10 and margin - drags[worst] >= 0:
        return worst
    if margin + fatigue >= 0:
        return "fatigue"
    # Even a rested pair would be refused.
    drags["caution"] = -caution
    return min(drags, key=drags.get)


def evaluate(person, mission, fatigue, *, social=0, morale=0, tired="Knight", modifiers=None, roll=0):
    """Score one vote. A refusal has a cause. Fatigue also names who is tired."""
    modifiers = modifiers or {}
    motivation = getattr(person, mission.value)
    margin = 65 + motivation - person.caution - fatigue + social + morale + sum(modifiers.values())
    if fatigue >= 95:
        return {"vote": "rest", "reason": f"{tired} can barely stand.",
                "cause": "fatigue", "tired": tired}
    cause = refusal_cause(margin, fatigue, person.caution, social, morale, modifiers) if margin < 0 else None
    extras = "".join(f" {value:+d} {key}" for key,value in modifiers.items())
    if roll and -5 <= margin <= 5 and cause != "relationship":
        margin += roll
        extras += f" {roll:+d} impulse"
    else:
        roll = 0
    detail = (f"65 base + {motivation} {mission.value} − {person.caution} caution "
              f"− {fatigue} fatigue {social:+d} relationship {morale:+d} morale{extras} = {margin}")
    result = {"vote": "rest" if margin < 0 else "join", "reason": detail, "social": social, "morale": morale, "margin": margin}
    if roll:
        result["roll"] = roll
    if margin < 0:
        result["cause"] = cause or "impulse"
        if result["cause"] == "fatigue":
            result["tired"] = tired
    return result


def invitation(fatigue, mission_id):
    mission = MISSIONS[mission_id]
    wizard = evaluate(WIZARD, mission, fatigue)
    knight = evaluate(KNIGHT, mission, fatigue)
    return {"wizard": wizard, "knight": knight}
