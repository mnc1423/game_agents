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


def evaluate(person, mission, fatigue, *, social=0, morale=0, tired="Knight", modifiers=None):
    modifiers = modifiers or {}
    motivation = getattr(person, mission.value)
    margin = 65 + motivation - person.caution - fatigue + social + morale + sum(modifiers.values())
    if fatigue >= 95:
        return {"vote": "rest", "reason": f"{tired} can barely stand."}
    extras = "".join(f" {value:+d} {key}" for key,value in modifiers.items())
    detail = (f"65 base + {motivation} {mission.value} − {person.caution} caution "
              f"− {fatigue} fatigue {social:+d} relationship {morale:+d} morale{extras} = {margin}")
    return {"vote": "rest" if margin < 0 else "join", "reason": detail, "social": social, "morale": morale, "margin": margin}


def invitation(fatigue, mission_id):
    mission = MISSIONS[mission_id]
    wizard = evaluate(WIZARD, mission, fatigue)
    knight = evaluate(KNIGHT, mission, fatigue)
    return {"wizard": wizard, "knight": knight}
